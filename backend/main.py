"""
한국투자증권 자동매매 백엔드 API
FastAPI 기반 RESTful API 서버
멀티 종목 지원
"""
from fastapi import FastAPI, HTTPException, Depends, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional, List, Dict
from datetime import datetime
import asyncio
import sys
import os

# 같은 디렉토리의 모듈 import
import kis_auth
import kis_api
import logic
import config_manager
import stock_info
import trading_bot
import backtest

app = FastAPI(
    title="한국투자증권 자동매매 API",
    description="모의투자 자동매매 시스템 백엔드 API (멀티 종목 지원)",
    version="3.0.0"
)

# CORS 설정 (Next.js 개발 서버 허용)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost:3001", "http://localhost:3100"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ===== Request/Response Models =====

class StockSearchRequest(BaseModel):
    query: str
    limit: int = 20

class StockInfo(BaseModel):
    code: str
    name: str
    market: str
    prev_close: Optional[int] = None

class TradingConfig(BaseModel):
    total_capital: int
    k_value: float
    test_mode: bool
    # 익절 설정
    take_profit_type: Optional[str] = "range"  # "range" 또는 "fixed"
    take_profit_multiplier: Optional[float] = 1.0  # 변동폭 비례 승수
    take_profit_pct: Optional[float] = 3.0  # 고정 % 익절

# 멀티 종목 설정
class StockConfigItem(BaseModel):
    symbol: str
    name: str
    market: str
    enabled: bool = True
    capital: int = 0  # 종목별 투자금액 (0이면 균등 배분)

class ConfigUpdateV2(BaseModel):
    stocks: Optional[List[StockConfigItem]] = None
    trading: Optional[TradingConfig] = None

# 하위 호환용
class StockConfig(BaseModel):
    symbol: str
    name: str
    market: str

class ConfigUpdate(BaseModel):
    stock: Optional[StockConfig] = None
    stocks: Optional[List[StockConfigItem]] = None  # 멀티 종목
    trading: Optional[TradingConfig] = None

class TradeRecord(BaseModel):
    date: str
    time: str
    symbol: str
    price: int
    quantity: int
    atr: float

# 개별 종목 상태
class StockTradingStatus(BaseModel):
    stock_code: str
    stock_name: str
    status: str
    running: bool = False
    current_price: Optional[int] = None
    target_price: Optional[int] = None
    open_price: Optional[int] = None
    range_14min: Optional[int] = None
    atr: Optional[float] = None
    atr_pct: Optional[float] = None
    risk_level: Optional[str] = None
    buy_qty: int = 0
    bought: bool = False
    buy_price: Optional[int] = None
    sold: bool = False
    sell_price: Optional[int] = None
    profit_loss: Optional[int] = None
    profit_loss_pct: Optional[float] = None

# 전체 매매 상태
class MultiTradingStatus(BaseModel):
    bot_running: bool = False
    running_count: int = 0
    total_count: int = 0
    stocks: Dict[str, StockTradingStatus] = {}

# ===== Global State =====
trading_states: Dict[str, dict] = {}  # {종목코드: 상태}
manager_running = False

# 봇 매니저 태스크
_manager_task: Optional[asyncio.Task] = None


def on_manager_status_update(state: dict):
    """멀티봇 매니저 상태 업데이트 콜백"""
    global trading_states, manager_running

    if state.get("type") == "bot_update":
        # 개별 봇 상태 업데이트
        stock_code = state.get("stock_code")
        if stock_code and state.get("state"):
            trading_states[stock_code] = state["state"]

        # 전체 상태도 업데이트
        if state.get("all_statuses"):
            trading_states.update(state["all_statuses"])

    manager = trading_bot.get_manager()
    manager_running = manager.is_running()


# ===== API Endpoints =====

@app.get("/")
async def root():
    """API 헬스 체크"""
    return {
        "message": "한국투자증권 자동매매 API",
        "version": "3.0.0",
        "status": "running",
        "features": ["multi-stock"]
    }

@app.get("/api/health")
async def health_check():
    """서버 상태 확인"""
    return {"status": "healthy", "timestamp": datetime.now().isoformat()}

# ===== 인증 관련 =====

@app.post("/api/auth/token")
async def get_auth_token():
    """한국투자증권 API 인증 토큰 발급"""
    try:
        from kis_auth import URL_BASE
        import requests
        import json

        import toml
        # Docker 환경변수 SECRETS_DIR 우선 사용
        secrets_dir = os.environ.get('SECRETS_DIR')
        if secrets_dir:
            secrets_path = os.path.join(secrets_dir, '.streamlit', 'secrets.toml')
        else:
            secrets_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), '.streamlit', 'secrets.toml')
        secrets = toml.load(secrets_path)

        APP_KEY = secrets["APP_KEY"]
        APP_SECRET = secrets["APP_SECRET"]

        headers = {"content-type": "application/json"}
        body = {
            "grant_type": "client_credentials",
            "appkey": APP_KEY,
            "appsecret": APP_SECRET
        }

        PATH = "oauth2/tokenP"
        URL = f"{URL_BASE}/{PATH}"

        res = requests.post(URL, headers=headers, data=json.dumps(body))

        if res.status_code == 200:
            data = res.json()
            return {
                "success": True,
                "token": data.get("access_token"),
                "expires_in": data.get("expires_in", 86400)
            }
        else:
            raise HTTPException(status_code=400, detail=f"인증 실패: {res.text}")

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"토큰 발급 실패: {str(e)}")

# ===== 종목 관련 =====

@app.post("/api/stocks/search", response_model=List[StockInfo])
async def search_stocks(request: StockSearchRequest):
    """종목 검색"""
    try:
        import stock_info
        results = stock_info.search_stocks_by_name(request.query, request.limit)

        return [
            StockInfo(
                code=r['code'],
                name=r['name'],
                market=r['market'],
                prev_close=None
            )
            for r in results
        ]
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"검색 실패: {str(e)}")

@app.get("/api/stocks/{code}/info")
async def get_stock_info(code: str):
    """종목 상세 정보 조회"""
    try:
        token = kis_auth.auth()
        if not token:
            raise HTTPException(status_code=401, detail="인증 토큰 발급 실패")

        info = kis_api.get_stock_info(code, token)
        if not info:
            raise HTTPException(status_code=404, detail="종목 정보를 찾을 수 없습니다")

        prev_close = kis_api.get_previous_close_price(code, token)

        return {
            "code": info['code'],
            "name": info['name'],
            "market": info['market'],
            "price": info['price'],
            "prev_close": prev_close
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"조회 실패: {str(e)}")

# ===== 계좌 관련 =====

@app.get("/api/account/balance")
async def get_account_balance():
    """계좌 잔고 조회"""
    try:
        token = kis_auth.auth()
        if not token:
            raise HTTPException(status_code=401, detail="인증 토큰 발급 실패")

        # 예수금 조회
        balance = kis_api.get_balance(token)

        # 보유 주식 조회
        holdings = kis_api.get_stock_holdings(token)

        # 보유 주식 총 평가금액 계산
        total_stock_value = sum(h.get('current_price', 0) * h.get('qty', 0) for h in holdings) if holdings else 0
        total_profit_loss = sum(h.get('profit_loss', 0) for h in holdings) if holdings else 0

        return {
            "success": True,
            "balance": balance,  # 예수금
            "holdings": holdings or [],  # 보유 주식 리스트
            "total_stock_value": total_stock_value,  # 주식 평가금액
            "total_assets": balance + total_stock_value,  # 총 자산
            "total_profit_loss": total_profit_loss  # 총 평가손익
        }

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"잔고 조회 실패: {str(e)}")


# ===== 설정 관련 =====

@app.get("/api/config")
async def get_config():
    """현재 설정 조회"""
    try:
        config = config_manager.load_config()

        # 하위 호환: stock 필드도 제공
        if "stocks" in config and config["stocks"]:
            first_stock = config["stocks"][0]
            config["stock"] = {
                "symbol": first_stock["symbol"],
                "name": first_stock["name"],
                "market": first_stock["market"]
            }

        return config
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"설정 로드 실패: {str(e)}")

@app.put("/api/config")
async def update_config(config_update: ConfigUpdate):
    """설정 업데이트 (멀티 종목 지원)"""
    try:
        config = config_manager.load_config()

        # 멀티 종목 업데이트
        if config_update.stocks:
            stocks_data = [
                {
                    "symbol": s.symbol,
                    "name": s.name,
                    "market": s.market,
                    "enabled": s.enabled,
                    "capital": s.capital
                }
                for s in config_update.stocks
            ]
            config = config_manager.update_stocks_config(config, stocks_data)

        # 하위 호환: 단일 종목 업데이트
        elif config_update.stock:
            config = config_manager.update_stock_config(
                config,
                config_update.stock.symbol,
                config_update.stock.name,
                config_update.stock.market
            )

        # 매매 설정 업데이트
        if config_update.trading:
            config = config_manager.update_trading_config(
                config,
                config_update.trading.total_capital,
                config_update.trading.k_value,
                config_update.trading.test_mode,
                take_profit_type=config_update.trading.take_profit_type,
                take_profit_multiplier=config_update.trading.take_profit_multiplier,
                take_profit_pct=config_update.trading.take_profit_pct
            )

        if config_manager.save_config(config):
            # 하위 호환: stock 필드 추가
            if "stocks" in config and config["stocks"]:
                first_stock = config["stocks"][0]
                config["stock"] = {
                    "symbol": first_stock["symbol"],
                    "name": first_stock["name"],
                    "market": first_stock["market"]
                }
            return {"success": True, "config": config}
        else:
            raise HTTPException(status_code=500, detail="설정 저장 실패")

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"설정 업데이트 실패: {str(e)}")

@app.post("/api/config/stocks/add")
async def add_stock(stock: StockConfigItem):
    """종목 추가"""
    try:
        config = config_manager.load_config()
        config = config_manager.add_stock(
            config,
            stock.symbol,
            stock.name,
            stock.market,
            stock.enabled
        )

        if config_manager.save_config(config):
            return {"success": True, "stocks": config.get("stocks", [])}
        else:
            raise HTTPException(status_code=500, detail="저장 실패")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"종목 추가 실패: {str(e)}")

@app.delete("/api/config/stocks/{symbol}")
async def remove_stock(symbol: str):
    """종목 삭제"""
    try:
        config = config_manager.load_config()
        config = config_manager.remove_stock(config, symbol)

        if config_manager.save_config(config):
            return {"success": True, "stocks": config.get("stocks", [])}
        else:
            raise HTTPException(status_code=500, detail="저장 실패")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"종목 삭제 실패: {str(e)}")

@app.patch("/api/config/stocks/{symbol}/toggle")
async def toggle_stock(symbol: str, enabled: bool):
    """종목 활성화/비활성화"""
    try:
        config = config_manager.load_config()
        config = config_manager.toggle_stock(config, symbol, enabled)

        if config_manager.save_config(config):
            return {"success": True, "stocks": config.get("stocks", [])}
        else:
            raise HTTPException(status_code=500, detail="저장 실패")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"토글 실패: {str(e)}")

@app.post("/api/config/reset")
async def reset_config():
    """설정 초기화"""
    try:
        config = config_manager.reset_config()
        return {"success": True, "config": config}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"설정 초기화 실패: {str(e)}")

# ===== 매매 관련 (멀티 종목) =====

@app.get("/api/trading/status")
async def get_trading_status():
    """전체 매매 상태 조회"""
    global trading_states, manager_running

    config = config_manager.load_config()
    enabled_stocks = config_manager.get_enabled_stocks(config)

    manager = trading_bot.get_manager()
    running_count = manager.get_running_count() if manager else 0

    # 매니저에서 직접 상태 가져오기
    manager_statuses = manager.get_all_statuses() if manager else {}

    # 응답 구성
    stocks_status = {}
    for stock in enabled_stocks:
        code = stock["symbol"]

        # 우선순위: 매니저 상태 > trading_states > 기본값
        if code in manager_statuses:
            state = manager_statuses[code]
            stocks_status[code] = {
                "stock_code": code,
                "stock_name": stock["name"],
                "status": state.get("status", "대기"),
                "running": state.get("running", False),
                "current_price": state.get("current_price"),
                "target_price": state.get("target_price"),
                "open_price": state.get("open_price"),
                "range_14min": state.get("range_14min"),
                "atr": state.get("atr"),
                "atr_pct": state.get("atr_pct"),
                "risk_level": state.get("risk_level"),
                "buy_qty": state.get("buy_qty", 0),
                "bought": state.get("bought", False),
                "buy_price": state.get("buy_price"),
                "sold": state.get("sold", False),
                "sell_price": state.get("sell_price"),
                "profit_loss": state.get("profit_loss"),
                "profit_loss_pct": state.get("profit_loss_pct")
            }
        elif code in trading_states:
            state = trading_states[code]
            stocks_status[code] = {
                "stock_code": code,
                "stock_name": stock["name"],
                "status": state.get("status", "대기"),
                "running": state.get("running", False),
                "current_price": state.get("current_price"),
                "target_price": state.get("target_price"),
                "open_price": state.get("open_price"),
                "range_14min": state.get("range_14min"),
                "atr": state.get("atr"),
                "atr_pct": state.get("atr_pct"),
                "risk_level": state.get("risk_level"),
                "buy_qty": state.get("buy_qty", 0),
                "bought": state.get("bought", False),
                "buy_price": state.get("buy_price"),
                "sold": state.get("sold", False),
                "sell_price": state.get("sell_price"),
                "profit_loss": state.get("profit_loss"),
                "profit_loss_pct": state.get("profit_loss_pct")
            }
        else:
            stocks_status[code] = {
                "stock_code": code,
                "stock_name": stock["name"],
                "status": "대기",
                "running": False
            }

    # manager_running 업데이트
    if manager:
        manager_running = manager.is_running()

    return {
        "bot_running": manager_running,
        "running_count": running_count,
        "total_count": len(enabled_stocks),
        "stocks": stocks_status
    }

@app.get("/api/trading/status/{stock_code}")
async def get_stock_trading_status(stock_code: str):
    """특정 종목 매매 상태 조회"""
    if stock_code in trading_states:
        return trading_states[stock_code]
    return {"status": "대기", "stock_code": stock_code}

@app.post("/api/trading/start")
async def start_trading(background_tasks: BackgroundTasks):
    """자동매매 시작 (멀티 종목)"""
    global _manager_task, manager_running, trading_states

    try:
        if manager_running:
            raise HTTPException(status_code=400, detail="이미 매매가 실행 중입니다")

        # 상태 초기화
        trading_states.clear()

        # 새 매니저 생성
        manager = trading_bot.create_new_manager(on_status_update=on_manager_status_update)

        # 백그라운드에서 매니저 실행
        _manager_task = asyncio.create_task(manager.start())

        manager_running = True

        config = config_manager.load_config()
        enabled_count = len(config_manager.get_enabled_stocks(config))

        return {
            "success": True,
            "message": f"{enabled_count}개 종목 자동매매가 시작되었습니다"
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"매매 시작 실패: {str(e)}")

@app.post("/api/trading/stop")
async def stop_trading():
    """자동매매 중지 (모든 종목)"""
    global _manager_task, manager_running

    try:
        manager = trading_bot.get_manager()
        manager.stop_sync()

        # 태스크 취소
        if _manager_task and not _manager_task.done():
            _manager_task.cancel()
            try:
                await _manager_task
            except asyncio.CancelledError:
                pass

        manager_running = False

        return {"success": True, "message": "자동매매가 중지되었습니다"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"매매 중지 실패: {str(e)}")


class DynamicStockRequest(BaseModel):
    symbol: str
    name: str


@app.post("/api/trading/start/{symbol}")
async def start_single_stock(symbol: str):
    """단일 종목 자동매매 시작"""
    global manager_running

    try:
        manager = trading_bot.get_manager()

        # 매니저가 초기화되지 않았거나 콜백이 없으면 새로 생성
        if manager is None or manager.on_status_update is None:
            manager = trading_bot.create_new_manager(on_status_update=on_manager_status_update)

        result = await manager.start_single(symbol)

        if result["success"]:
            manager_running = True
            # 초기 상태 설정
            config = config_manager.load_config()
            for stock in config_manager.get_enabled_stocks(config):
                if stock["symbol"] == symbol:
                    trading_states[symbol] = {
                        "stock_code": symbol,
                        "stock_name": stock["name"],
                        "status": "시작 중...",
                        "running": True
                    }
                    break
            return {
                "success": True,
                "message": result["message"],
                "capital": result.get("capital")
            }
        else:
            raise HTTPException(status_code=400, detail=result["message"])

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"종목 시작 실패: {str(e)}")


@app.post("/api/trading/stop/{symbol}")
async def stop_single_stock(symbol: str):
    """단일 종목 자동매매 중지"""
    global manager_running

    try:
        manager = trading_bot.get_manager()
        if manager is None:
            raise HTTPException(status_code=400, detail="매매가 실행 중이 아닙니다.")

        result = await manager.stop_single(symbol)

        if result["success"]:
            # 상태에서 제거
            if symbol in trading_states:
                trading_states[symbol]["running"] = False
                trading_states[symbol]["status"] = "중지됨"

            # 모든 봇이 중지되면 manager_running = False
            if not manager.is_running():
                manager_running = False

            return {"success": True, "message": result["message"]}
        else:
            raise HTTPException(status_code=400, detail=result["message"])

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"종목 중지 실패: {str(e)}")


@app.post("/api/trading/add-stock")
async def add_stock_dynamic(request: DynamicStockRequest):
    """
    매매 중 동적으로 종목 추가
    새 종목은 독립적인 루프로 실행됩니다 (시가 → 14분 변동폭 → 매수 → 매도)
    """
    global manager_running

    try:
        if not manager_running:
            raise HTTPException(
                status_code=400,
                detail="매매가 실행 중이 아닙니다. 먼저 매매를 시작하세요."
            )

        manager = trading_bot.get_manager()
        result = await manager.add_stock(request.symbol, request.name)

        if result["success"]:
            return {
                "success": True,
                "message": result["message"],
                "capital_per_stock": result.get("capital_per_stock")
            }
        else:
            raise HTTPException(status_code=400, detail=result["message"])

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"종목 추가 실패: {str(e)}")


@app.delete("/api/trading/remove-stock/{symbol}")
async def remove_stock_dynamic(symbol: str):
    """
    매매 중 동적으로 종목 제거
    해당 종목의 봇이 중지되고 제거됩니다.
    """
    global manager_running

    try:
        if not manager_running:
            raise HTTPException(
                status_code=400,
                detail="매매가 실행 중이 아닙니다."
            )

        manager = trading_bot.get_manager()
        result = await manager.remove_stock(symbol)

        if result["success"]:
            # 상태에서도 제거
            if symbol in trading_states:
                del trading_states[symbol]

            return {"success": True, "message": result["message"]}
        else:
            raise HTTPException(status_code=400, detail=result["message"])

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"종목 제거 실패: {str(e)}")

@app.get("/api/trading/logs")
async def get_trade_logs():
    """매매 기록 조회"""
    try:
        import pandas as pd
        LOG_FILE = os.path.join(os.path.dirname(os.path.dirname(__file__)), "trade_log.csv")

        if not os.path.isfile(LOG_FILE):
            return {"logs": [], "total": 0}

        log_df = pd.read_csv(LOG_FILE)

        if log_df.empty:
            return {"logs": [], "total": 0}

        # 열 이름 확인
        date_col = '매수일자' if '매수일자' in log_df.columns else 'Date'
        time_col = '매수시간' if '매수시간' in log_df.columns else 'Time'
        symbol_col = '종목코드' if '종목코드' in log_df.columns else 'Symbol'
        price_col = '매수가격' if '매수가격' in log_df.columns else 'Price'
        qty_col = '매수수량' if '매수수량' in log_df.columns else 'Qty'
        atr_col = 'ATR변동성' if 'ATR변동성' in log_df.columns else 'ATR'

        logs = []
        for _, row in log_df.iterrows():
            try:
                price_val = row[price_col]
                qty_val = row[qty_col]

                # 매도 기록인지 확인
                if isinstance(price_val, str) and price_val.startswith("매도:"):
                    logs.append({
                        "date": row[date_col],
                        "time": row[time_col],
                        "symbol": row[symbol_col],
                        "type": "sell",
                        "price": price_val,
                        "quantity": int(qty_val),
                        "atr": str(row[atr_col])
                    })
                else:
                    logs.append({
                        "date": row[date_col],
                        "time": row[time_col],
                        "symbol": row[symbol_col],
                        "type": "buy",
                        "price": int(price_val),
                        "quantity": int(qty_val),
                        "atr": float(row[atr_col]),
                        "total_amount": int(price_val) * int(qty_val)
                    })
            except (ValueError, TypeError):
                continue

        return {
            "logs": logs[::-1],  # 최신순
            "total": len(logs)
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"로그 조회 실패: {str(e)}")


@app.delete("/api/trading/logs")
async def delete_trade_logs():
    """매매 기록 전체 삭제"""
    try:
        LOG_FILE = os.path.join(os.path.dirname(os.path.dirname(__file__)), "trade_log.csv")

        if os.path.isfile(LOG_FILE):
            os.remove(LOG_FILE)
            return {"success": True, "message": "매매 기록이 삭제되었습니다."}
        else:
            return {"success": True, "message": "삭제할 매매 기록이 없습니다."}

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"로그 삭제 실패: {str(e)}")


# ===== 백테스트 관련 =====

class BacktestRequest(BaseModel):
    symbol: str
    days: int = 30
    total_capital: int = 3000000
    k_value: float = 0.5

class KOptimizationRequest(BaseModel):
    symbol: str
    days: int = 30
    total_capital: int = 3000000
    k_min: float = 0.3
    k_max: float = 0.8
    k_step: float = 0.1

@app.post("/api/backtest/run")
async def run_backtest_api(request: BacktestRequest):
    """백테스트 실행"""
    try:
        result = backtest.run_backtest(
            symbol=request.symbol,
            days=request.days,
            total_capital=request.total_capital,
            k_value=request.k_value
        )

        if result is None:
            raise HTTPException(status_code=404, detail="데이터를 가져올 수 없습니다. 종목 코드를 확인하세요.")

        return {"success": True, "result": result}

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"백테스트 실패: {str(e)}")

@app.post("/api/backtest/optimize-k")
async def optimize_k_api(request: KOptimizationRequest):
    """최적 K값 탐색"""
    try:
        results = backtest.run_k_optimization(
            symbol=request.symbol,
            days=request.days,
            total_capital=request.total_capital,
            k_range=(request.k_min, request.k_max),
            k_step=request.k_step
        )

        if not results:
            raise HTTPException(status_code=404, detail="데이터를 가져올 수 없습니다.")

        return {
            "success": True,
            "best_k": results[0]['k_value'] if results else None,
            "results": results
        }

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"K값 최적화 실패: {str(e)}")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8100, reload=True)
