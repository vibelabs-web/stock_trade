"""
한국투자증권 자동매매 백엔드 API
FastAPI 기반 RESTful API 서버
"""
from fastapi import FastAPI, HTTPException, Depends, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional, List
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
    description="모의투자 자동매매 시스템 백엔드 API",
    version="2.0.0"
)

# CORS 설정 (Next.js 개발 서버 허용)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost:3001"],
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

class StockConfig(BaseModel):
    symbol: str
    name: str
    market: str

class ConfigUpdate(BaseModel):
    stock: Optional[StockConfig] = None
    trading: Optional[TradingConfig] = None

class TradeRecord(BaseModel):
    date: str
    time: str
    symbol: str
    price: int
    quantity: int
    atr: float

class TradingStatus(BaseModel):
    status: str  # 대기, 실행중, 매수완료, 중지
    bot_running: bool = False
    current_price: Optional[int] = None
    target_price: Optional[int] = None
    open_price: Optional[int] = None
    range_14min: Optional[int] = None
    atr: Optional[float] = None
    atr_pct: Optional[float] = None
    risk_level: Optional[str] = None
    buy_qty: int = 0
    bought: bool = False

# ===== Global State (실제로는 Redis 등 사용 권장) =====
trading_state = {
    "status": "대기",
    "bot_running": False,
    "current_price": None,
    "target_price": None,
    "open_price": None,
    "range_14min": None,
    "atr": None,
    "atr_pct": None,
    "risk_level": None,
    "buy_qty": 0,
    "bought": False
}

# 봇 인스턴스
_bot_task: Optional[asyncio.Task] = None


def on_bot_status_update(state: dict):
    """봇 상태 업데이트 콜백"""
    global trading_state
    trading_state.update(state)
    trading_state["bot_running"] = state.get("status", "").startswith(("⏳", "📊", "✅", "👀", "🚀", "🛠"))

# ===== API Endpoints =====

@app.get("/")
async def root():
    """API 헬스 체크"""
    return {
        "message": "한국투자증권 자동매매 API",
        "version": "2.0.0",
        "status": "running"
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
        # session_state 대신 직접 토큰 발급
        from kis_auth import URL_BASE
        import requests
        import json
        
        # secrets.toml 대신 환경변수나 설정 파일에서 읽기
        config = config_manager.load_config()
        
        # 실제로는 .env 파일이나 환경변수에서 읽어야 함
        import toml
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
        # stock_info 모듈의 검색 함수 사용 (토큰 없이)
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
        
        # 전날 종가 조회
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

# ===== 설정 관련 =====

@app.get("/api/config")
async def get_config():
    """현재 설정 조회"""
    try:
        config = config_manager.load_config()
        return config
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"설정 로드 실패: {str(e)}")

@app.put("/api/config")
async def update_config(config_update: ConfigUpdate):
    """설정 업데이트"""
    try:
        config = config_manager.load_config()
        
        if config_update.stock:
            config = config_manager.update_stock_config(
                config,
                config_update.stock.symbol,
                config_update.stock.name,
                config_update.stock.market
            )
        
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
            return {"success": True, "config": config}
        else:
            raise HTTPException(status_code=500, detail="설정 저장 실패")
            
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"설정 업데이트 실패: {str(e)}")

@app.post("/api/config/reset")
async def reset_config():
    """설정 초기화"""
    try:
        config = config_manager.reset_config()
        return {"success": True, "config": config}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"설정 초기화 실패: {str(e)}")

# ===== 매매 관련 =====

@app.get("/api/trading/status")
async def get_trading_status():
    """매매 상태 조회"""
    return TradingStatus(**trading_state)

@app.post("/api/trading/start")
async def start_trading(background_tasks: BackgroundTasks):
    """자동매매 시작"""
    global _bot_task

    try:
        if trading_state["bot_running"]:
            raise HTTPException(status_code=400, detail="이미 매매가 실행 중입니다")

        # 새 봇 인스턴스 생성
        bot = trading_bot.create_new_bot(on_status_update=on_bot_status_update)

        # 백그라운드에서 봇 실행
        _bot_task = asyncio.create_task(bot.run())

        trading_state["bot_running"] = True
        trading_state["status"] = "시작 중..."

        return {"success": True, "message": "자동매매가 시작되었습니다"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"매매 시작 실패: {str(e)}")

@app.post("/api/trading/stop")
async def stop_trading():
    """자동매매 중지"""
    global _bot_task

    try:
        # 봇 중지
        bot = trading_bot.get_bot()
        bot.stop()

        # 태스크 취소
        if _bot_task and not _bot_task.done():
            _bot_task.cancel()
            try:
                await _bot_task
            except asyncio.CancelledError:
                pass

        trading_state["bot_running"] = False
        trading_state["status"] = "중지"

        return {"success": True, "message": "자동매매가 중지되었습니다"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"매매 중지 실패: {str(e)}")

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
            logs.append({
                "date": row[date_col],
                "time": row[time_col],
                "symbol": row[symbol_col],
                "price": int(row[price_col]),
                "quantity": int(row[qty_col]),
                "atr": float(row[atr_col]),
                "total_amount": int(row[price_col]) * int(row[qty_col])
            })
        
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
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)

