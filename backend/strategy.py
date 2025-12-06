import pandas as pd
import numpy as np
import logic

def calculate_atr(df, period=14):
    """
    Calculates Average True Range (ATR).
    df must have 'High', 'Low', 'Close' columns.
    """
    high_low = df['High'] - df['Low']
    high_close = np.abs(df['High'] - df['Close'].shift())
    low_close = np.abs(df['Low'] - df['Close'].shift())
    
    ranges = pd.concat([high_low, high_close, low_close], axis=1)
    true_range = np.max(ranges, axis=1)
    
    atr = true_range.rolling(window=period).mean()
    return atr

def get_target_price(df, k=0.5, code=None, token=None):
    """
    Calculates the breakdown target price based on Larry Williams Volatility Breakout.
    Target Buy Price = Today's Open + (14분 변동폭 * k)

    14분 변동폭 = 장 시작 후 14분간(09:00~09:14)의 고가-저가

    Args:
        df: OHLCV DataFrame (당일 시가 확인용)
        k: 변동성 계수 (기본 0.5)
        code: 종목 코드 (14분 변동폭 계산용)
        token: API 인증 토큰

    Returns:
        dict: {
            'target_price': 목표 매수가,
            'open_price': 당일 시가,
            'range_14min': 14분 변동폭,
            'status': 14분 변동폭 상태 (ongoing/closed/pre_market)
        }
    """
    today_open_row = df.iloc[-1]  # Today (Live)
    open_price = today_open_row['Open']

    # 14분 변동폭 계산
    if code and token:
        range_data = logic.get_14min_range(code, token)
        range_14min = range_data['range']
        status = range_data['status']
    else:
        # code/token이 없으면 fallback으로 전일 변동폭 사용
        last_close_row = df.iloc[-2]
        range_14min = last_close_row['High'] - last_close_row['Low']
        status = 'fallback_prev_day'

    target_price = open_price + (range_14min * k)

    return {
        'target_price': target_price,
        'open_price': open_price,
        'range_14min': range_14min,
        'status': status
    }

def calculate_position_size(total_capital, atr_value, stop_loss_atr_multiple=2.0, risk_per_trade=0.02):
    """
    Calculates position size based on ATR.
    Risk per trade = Total Capital * risk_per_trade (e.g., 2%)
    Stop Loss distance = ATR * stop_loss_atr_multiple
    Shares to buy = Risk Amount / Stop Loss distance
    """
    risk_amount = total_capital * risk_per_trade
    stop_loss_distance = atr_value * stop_loss_atr_multiple
    
    if stop_loss_distance == 0:
        return 0
    
    shares = risk_amount // stop_loss_distance
    return int(shares)
