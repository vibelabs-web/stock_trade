import pandas as pd
import numpy as np
from datetime import datetime, time
import kis_api
import kis_auth

def get_current_price(code, token):
    """
    Fetches the current real-time price of the stock.
    """
    return kis_api.get_current_price(code, token)


def get_today_open_price(code, token):
    """
    오늘 시가(장 시작가)를 조회합니다.
    분봉 데이터에서 09:00의 시가를 가져옵니다.
    """
    current_time_str = datetime.now().strftime("%H%M%S")
    df = kis_api.get_minute_ohlcv(code, token, time=current_time_str)

    if df is None or df.empty:
        return None

    # 오늘 데이터만 필터
    today_str = datetime.now().strftime("%Y-%m-%d")
    df['DateStr'] = df['Datetime'].dt.strftime("%Y-%m-%d")
    today_df = df[df['DateStr'] == today_str]

    if today_df.empty:
        return None

    # 가장 이른 시간(09:00)의 시가 반환
    today_df = today_df.sort_values('Datetime')
    return int(today_df.iloc[0]['Open'])

def get_14min_range(code, token):
    """
    Calculates the High-Low range for the first 14 minutes (09:00 - 09:14).
    
    Logic:
    1. Get today's minute candles.
    2. Filter for 09:00 <= Time <= 09:14.
    3. Calculate Max(High) and Min(Low).
    
    Returns:
        dict: {'high': max_h, 'low': min_l, 'range': max_h - min_l, 'status': 'ongoing' or 'closed'}
        If currently < 09:14, returns real-time high/low/range.
        If currently > 09:14, returns the fixed range from that period.
    """
    # Fetch minute data. We need to fetch enough data to cover the morning.
    # Default time param in API uses 'current' if we want latest? 
    # Or we construct a time like '093000' to be safe we get the morning data.
    # But to get UP TO CURRENT moment, better separate calls or logic?
    # Actually `get_minute_ohlcv` normally returns latest 30 mins or so if time is empty?
    # Or we pass a later time like '100000' to get 09:xx data.
    
    # Safe bet: Request with current time or 09:30+.
    # If it's early morning (e.g. 09:05), we need latest.
    current_time_str = datetime.now().strftime("%H%M%S")
    
    # Note: Using a future time in query usually gives latest available data up to that point.
    # Let's use a time slightly in future or just current time.
    df = kis_api.get_minute_ohlcv(code, token, time=current_time_str)
    
    if df is None or df.empty:
        return {'high': 0, 'low': 0, 'range': 0, 'status': 'no_data'}

    # Filter for Today
    today_str = datetime.now().strftime("%Y-%m-%d")
    df['DateStr'] = df['Datetime'].dt.strftime("%Y-%m-%d")
    today_df = df[df['DateStr'] == today_str]
    
    if today_df.empty:
        return {'high': 0, 'low': 0, 'range': 0, 'status': 'no_today_data'}

    # Filter for 09:00:00 to 09:14:00 (approx)
    # Market starts at 09:00. 
    # We want data where Time <= 09:14:00.
    # The API Time is usually HHMMSS.
    
    # Let's create a mask.
    # Be careful: We want EXCATLY first 14 minutes. 
    # 09:00 to 09:13 (14 candles)? Or 09:00 to 09:14 inclusive?
    # "14분간의 변동폭" -> usually means 09:00 ~ 09:14 (duration 14m?)
    # Let's assume inclusive of 09:14:00 or up to 09:13:59.
    # Logic: 090000 <= time < 091400.
    
    target_start = datetime.strptime(f"{today_str} 09:00:00", "%Y-%m-%d %H:%M:%S")
    target_end   = datetime.strptime(f"{today_str} 09:14:00", "%Y-%m-%d %H:%M:%S")
    
    # Filter
    mask = (today_df['Datetime'] >= target_start) & (today_df['Datetime'] <= target_end)
    period_df = today_df.loc[mask]
    
    if period_df.empty:
        # Before 09:00?
        return {'high': 0, 'low': 0, 'range': 0, 'status': 'pre_market'}
    
    # Calculate Range
    max_h = period_df['High'].max()
    min_l = period_df['Low'].min()
    rng = max_h - min_l
    
    now = datetime.now()
    status = 'closed' if now > target_end else 'ongoing'
    
    return {
        'high': max_h, 
        'low': min_l, 
        'range': rng, 
        'status': status
    }

def get_daily_atr(code, token, days=14):
    """
    Calculates 14-day ATR using daily OHLCV.
    """
    # Fetch ample daily data. We need at least days + 1 for True Range (shifted close).
    # Fetch 30 days to be safe.
    df = kis_api.get_daily_ohlcv(code, token)
    
    if df is None or len(df) < days + 1:
        return 0
    
    # Standard ATR Calculation
    df['Previous Close'] = df['Close'].shift(1)
    df['High-Low'] = df['High'] - df['Low']
    df['High-PrevClose'] = np.abs(df['High'] - df['Previous Close'])
    df['Low-PrevClose'] = np.abs(df['Low'] - df['Previous Close'])
    
    df['True Range'] = df[['High-Low', 'High-PrevClose', 'Low-PrevClose']].max(axis=1)
    
    # Simple Moving Average for ATR
    # Or Wilder's Smoothing? Standard usually implies SMA or Wilder.
    # Let's use simple rolling mean for simplicity unless specified.
    # User said "14일간의 ATR". Rolling mean is standard.
    
    df['ATR'] = df['True Range'].rolling(window=days).mean()
    
    current_atr = df['ATR'].iloc[-1]
    
    if pd.isna(current_atr):
        return 0
        
    return current_atr

def calculate_buy_amount(total_capital, atr_value, current_price):
    """
    Calculates buy quantity based on ATR Risk Management.

    [ATR Safety Table]
    ATR >= 3.0%: High Risk -> 5% Capital
    1.5% <= ATR < 3.0%: Mid Risk -> 10% Capital
    0.5% <= ATR < 1.5%: Safe Risk -> 20% Capital
    ATR < 0.5%: Low Volatility -> No Buy (0)

    Returns:
        dict: {
            'qty': int - 매수 수량,
            'atr_pct': float - ATR 백분율,
            'risk_level': str - 위험 등급,
            'allocation_pct': float - 자본 배분 비율,
            'investment_amount': float - 투자 금액
        }
    """
    if current_price == 0:
        return {
            'qty': 0,
            'atr_pct': 0,
            'risk_level': '계산불가',
            'allocation_pct': 0,
            'investment_amount': 0
        }

    atr_pct = (atr_value / current_price) * 100.0
    allocation_pct = 0.0
    risk_level = ''

    if atr_pct >= 3.0:
        allocation_pct = 0.05
        risk_level = '🔴 고위험 (High Risk)'
    elif atr_pct >= 1.5:
        allocation_pct = 0.10
        risk_level = '🟠 중위험 (Mid Risk)'
    elif atr_pct >= 0.5:
        allocation_pct = 0.20
        risk_level = '🟢 안전 (Safe)'
    else:
        allocation_pct = 0.0
        risk_level = '⚪ 저변동 (Low Volatility)'

    investment_amount = total_capital * allocation_pct
    buy_qty = int(investment_amount // current_price)

    return {
        'qty': buy_qty,
        'atr_pct': atr_pct,
        'risk_level': risk_level,
        'allocation_pct': allocation_pct,
        'investment_amount': investment_amount
    }
