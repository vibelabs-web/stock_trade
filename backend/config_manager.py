"""
설정 관리 모듈
사용자 설정을 TOML 파일로 저장하고 불러옵니다.
"""
import toml
import os
from datetime import datetime

# 프로젝트 루트의 config 파일 경로
CONFIG_FILE = os.path.join(os.path.dirname(os.path.dirname(__file__)), "user_config.toml")

DEFAULT_CONFIG = {
    "stock": {
        "symbol": "005930",
        "name": "삼성전자",
        "market": "KOSPI"
    },
    "trading": {
        "total_capital": 3000000,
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
                return config
        except Exception as e:
            print(f"설정 파일 로드 실패: {e}")
            return DEFAULT_CONFIG.copy()
    else:
        return DEFAULT_CONFIG.copy()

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

def get_stock_config(config):
    """종목 설정을 가져옵니다."""
    return config.get("stock", DEFAULT_CONFIG["stock"])

def get_trading_config(config):
    """매매 설정을 가져옵니다."""
    return config.get("trading", DEFAULT_CONFIG["trading"])

def update_stock_config(config, symbol, name, market):
    """종목 설정을 업데이트합니다."""
    if "stock" not in config:
        config["stock"] = {}
    config["stock"]["symbol"] = symbol
    config["stock"]["name"] = name
    config["stock"]["market"] = market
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

