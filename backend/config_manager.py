"""
설정 관리 모듈
사용자 설정을 TOML 파일로 저장하고 불러옵니다.
멀티 종목 지원
"""
import toml
import os
from datetime import datetime

# 프로젝트 루트의 config 파일 경로 (Docker 환경변수 지원)
_secrets_dir = os.environ.get('SECRETS_DIR')
if _secrets_dir:
    CONFIG_FILE = os.path.join(_secrets_dir, "user_config.toml")
else:
    CONFIG_FILE = os.path.join(os.path.dirname(os.path.dirname(__file__)), "user_config.toml")

DEFAULT_CONFIG = {
    # 멀티 종목 리스트 (최대 5개 권장)
    "stocks": [
        {
            "symbol": "005930",
            "name": "삼성전자",
            "market": "KOSPI",
            "enabled": True,  # 활성화 여부
            "capital": 0  # 종목별 투자금액 (0이면 균등 배분)
        }
    ],
    "trading": {
        "total_capital": 3000000,  # 전체 자본금 (종목별 개별 설정 안하면 균등 배분)
        "k_value": 0.5,
        "test_mode": False,
        # 익절 설정
        "take_profit_type": "range",  # "range" (변동폭 비례) 또는 "fixed" (고정 %)
        "take_profit_multiplier": 1.0,  # 변동폭 비례 시 승수 (M)
        "take_profit_pct": 3.0  # 고정 % 익절 시 목표 수익률
    },
    "last_updated": ""
}

def load_config():
    """
    설정 파일을 로드합니다.
    파일이 없으면 기본 설정을 반환합니다.
    """
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
                config = toml.load(f)
                # 기존 단일 종목 설정을 멀티 종목으로 마이그레이션
                config = migrate_to_multi_stock(config)
                return config
        except Exception as e:
            print(f"설정 파일 로드 실패: {e}")
            return DEFAULT_CONFIG.copy()
    else:
        return DEFAULT_CONFIG.copy()

def migrate_to_multi_stock(config):
    """기존 단일 종목 설정을 멀티 종목 구조로 마이그레이션"""
    if "stock" in config and "stocks" not in config:
        # 기존 단일 종목을 stocks 배열로 변환
        old_stock = config["stock"]
        config["stocks"] = [{
            "symbol": old_stock.get("symbol", "005930"),
            "name": old_stock.get("name", "삼성전자"),
            "market": old_stock.get("market", "KOSPI"),
            "enabled": True,
            "capital": 0
        }]
        del config["stock"]

    # 기존 종목에 capital 필드가 없으면 추가
    if "stocks" in config:
        for stock in config["stocks"]:
            if "capital" not in stock:
                stock["capital"] = 0

    return config

def save_config(config):
    """
    설정을 파일에 저장합니다.
    """
    try:
        config["last_updated"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with open(CONFIG_FILE, 'w', encoding='utf-8') as f:
            toml.dump(config, f)
        return True
    except Exception as e:
        print(f"설정 파일 저장 실패: {e}")
        return False

def get_stocks_config(config):
    """종목 리스트를 가져옵니다."""
    return config.get("stocks", DEFAULT_CONFIG["stocks"])

def get_enabled_stocks(config):
    """활성화된 종목만 가져옵니다."""
    stocks = get_stocks_config(config)
    return [s for s in stocks if s.get("enabled", True)]

def get_trading_config(config):
    """매매 설정을 가져옵니다."""
    return config.get("trading", DEFAULT_CONFIG["trading"])

def get_capital_per_stock(config):
    """
    종목당 배분 자본금을 계산합니다.
    개별 설정이 없는 종목들에 대해서만 균등 배분합니다.
    """
    trading = get_trading_config(config)
    enabled_stocks = get_enabled_stocks(config)
    if not enabled_stocks:
        return 0

    # 개별 설정된 금액 합계
    individual_sum = sum(s.get("capital", 0) for s in enabled_stocks if s.get("capital", 0) > 0)
    # 개별 설정 안된 종목 수
    no_capital_count = sum(1 for s in enabled_stocks if s.get("capital", 0) <= 0)

    # 남은 금액을 균등 배분
    remaining = trading["total_capital"] - individual_sum
    if no_capital_count > 0 and remaining > 0:
        return remaining // no_capital_count
    return 0


def get_stock_capital(config, symbol):
    """특정 종목의 투자금액을 가져옵니다."""
    enabled_stocks = get_enabled_stocks(config)
    for stock in enabled_stocks:
        if stock["symbol"] == symbol:
            capital = stock.get("capital", 0)
            if capital > 0:
                return capital
            # 개별 설정 없으면 균등 배분
            return get_capital_per_stock(config)
    return 0

def add_stock(config, symbol, name, market, enabled=True, capital=0):
    """종목을 추가합니다."""
    if "stocks" not in config:
        config["stocks"] = []

    # 중복 체크
    for stock in config["stocks"]:
        if stock["symbol"] == symbol:
            # 이미 존재하면 업데이트
            stock["name"] = name
            stock["market"] = market
            stock["enabled"] = enabled
            stock["capital"] = capital
            return config

    # 새 종목 추가
    config["stocks"].append({
        "symbol": symbol,
        "name": name,
        "market": market,
        "enabled": enabled,
        "capital": capital
    })
    return config


def update_stock_capital(config, symbol, capital):
    """종목의 투자금액을 업데이트합니다."""
    if "stocks" in config:
        for stock in config["stocks"]:
            if stock["symbol"] == symbol:
                stock["capital"] = capital
                break
    return config

def remove_stock(config, symbol):
    """종목을 삭제합니다."""
    if "stocks" in config:
        config["stocks"] = [s for s in config["stocks"] if s["symbol"] != symbol]
    return config

def toggle_stock(config, symbol, enabled):
    """종목 활성화/비활성화"""
    if "stocks" in config:
        for stock in config["stocks"]:
            if stock["symbol"] == symbol:
                stock["enabled"] = enabled
                break
    return config

def update_stocks_config(config, stocks):
    """종목 리스트 전체를 업데이트합니다."""
    config["stocks"] = stocks
    return config

def update_trading_config(config, total_capital, k_value, test_mode,
                          take_profit_type=None, take_profit_multiplier=None, take_profit_pct=None):
    """매매 설정을 업데이트합니다."""
    if "trading" not in config:
        config["trading"] = {}
    config["trading"]["total_capital"] = total_capital
    config["trading"]["k_value"] = k_value
    config["trading"]["test_mode"] = test_mode

    # 익절 설정 업데이트 (값이 제공된 경우에만)
    if take_profit_type is not None:
        config["trading"]["take_profit_type"] = take_profit_type
    if take_profit_multiplier is not None:
        config["trading"]["take_profit_multiplier"] = take_profit_multiplier
    if take_profit_pct is not None:
        config["trading"]["take_profit_pct"] = take_profit_pct

    return config

def reset_config():
    """설정을 초기화합니다."""
    if os.path.exists(CONFIG_FILE):
        os.remove(CONFIG_FILE)
    return DEFAULT_CONFIG.copy()

# 하위 호환성: 기존 단일 종목 API
def get_stock_config(config):
    """(하위 호환) 첫 번째 활성 종목을 반환합니다."""
    enabled = get_enabled_stocks(config)
    if enabled:
        stock = enabled[0]
        return {
            "symbol": stock["symbol"],
            "name": stock["name"],
            "market": stock["market"]
        }
    return DEFAULT_CONFIG["stocks"][0]

def update_stock_config(config, symbol, name, market):
    """(하위 호환) 첫 번째 종목을 업데이트합니다."""
    return add_stock(config, symbol, name, market, enabled=True)
