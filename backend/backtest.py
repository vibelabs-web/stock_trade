"""
백테스트 모듈
과거 데이터를 사용한 래리 윌리엄스 변동성 돌파 전략 시뮬레이션
"""
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import Optional, List, Dict
from dataclasses import dataclass, asdict

import kis_auth
import kis_api
import logic


@dataclass
class TradeResult:
    """개별 거래 결과"""
    date: str
    open_price: int
    range_14min: int
    target_price: int
    entry_price: Optional[int]  # 매수가 (None이면 미체결)
    exit_price: Optional[int]   # 매도가 (종가 청산)
    atr: float
    atr_pct: float
    risk_level: str
    buy_qty: int
    invested_amount: int
    profit_loss: int            # 손익 (원)
    profit_loss_pct: float      # 수익률 (%)
    is_executed: bool           # 매수 체결 여부


@dataclass
class BacktestResult:
    """백테스트 전체 결과"""
    symbol: str
    symbol_name: str
    start_date: str
    end_date: str
    total_capital: int
    k_value: float
    total_trades: int           # 총 거래 횟수
    win_trades: int             # 수익 거래
    loss_trades: int            # 손실 거래
    no_entry_days: int          # 미체결 일수
    win_rate: float             # 승률 (%)
    total_profit_loss: int      # 총 손익 (원)
    total_return_pct: float     # 총 수익률 (%)
    max_drawdown_pct: float     # 최대 낙폭 (%)
    avg_profit_per_trade: int   # 평균 거래당 손익
    trades: List[Dict]          # 개별 거래 내역


class Backtester:
    """백테스트 실행기"""

    def __init__(self, symbol: str, total_capital: int = 3000000, k_value: float = 0.5):
        self.symbol = symbol
        self.total_capital = total_capital
        self.k_value = k_value
        self.token = None
        self.symbol_name = ""

    def _get_token(self):
        """API 토큰 발급"""
        if not self.token:
            self.token = kis_auth.auth()
        return self.token

    def _fetch_daily_data(self, days: int = 60) -> Optional[pd.DataFrame]:
        """일봉 데이터 조회"""
        token = self._get_token()
        if not token:
            return None

        df = kis_api.get_daily_ohlcv(self.symbol, token)
        if df is None or df.empty:
            return None

        # 종목명 조회
        info = kis_api.get_stock_info(self.symbol, token)
        if info:
            self.symbol_name = info.get('name', self.symbol)

        return df.tail(days)

    def _calculate_atr(self, df: pd.DataFrame, idx: int, period: int = 14) -> float:
        """특정 시점까지의 ATR 계산"""
        if idx < period:
            return 0

        subset = df.iloc[max(0, idx - period):idx + 1].copy()

        subset['Previous Close'] = subset['Close'].shift(1)
        subset['High-Low'] = subset['High'] - subset['Low']
        subset['High-PrevClose'] = np.abs(subset['High'] - subset['Previous Close'])
        subset['Low-PrevClose'] = np.abs(subset['Low'] - subset['Previous Close'])

        subset['True Range'] = subset[['High-Low', 'High-PrevClose', 'Low-PrevClose']].max(axis=1)

        atr = subset['True Range'].rolling(window=period).mean().iloc[-1]

        return atr if not pd.isna(atr) else 0

    def _simulate_14min_range(self, row: pd.Series) -> int:
        """
        14분 변동폭 시뮬레이션
        실제로는 분봉 데이터가 필요하지만, 일봉으로 추정
        가정: 14분 변동폭 ≈ 일일 변동폭의 30~50%
        """
        daily_range = row['High'] - row['Low']
        # 장 초반 14분은 전체 변동폭의 약 35% 정도로 추정
        simulated_range = int(daily_range * 0.35)
        return max(simulated_range, 1)

    def _calculate_buy_amount(self, atr: float, current_price: int) -> Dict:
        """ATR 기반 매수 수량 계산"""
        return logic.calculate_buy_amount(self.total_capital, atr, current_price)

    def run(self, days: int = 30) -> Optional[BacktestResult]:
        """
        백테스트 실행

        Args:
            days: 백테스트 기간 (일)

        Returns:
            BacktestResult: 백테스트 결과
        """
        # 데이터 조회 (ATR 계산을 위해 추가 데이터 필요)
        df = self._fetch_daily_data(days + 20)
        if df is None or len(df) < 20:
            return None

        trades: List[TradeResult] = []
        cumulative_pnl = 0
        peak_capital = self.total_capital
        max_drawdown = 0

        # 백테스트 시작 인덱스 (ATR 계산을 위해 14일 이후부터)
        start_idx = max(14, len(df) - days)

        for idx in range(start_idx, len(df)):
            row = df.iloc[idx]
            prev_row = df.iloc[idx - 1] if idx > 0 else row

            # 당일 데이터
            date_str = row['Date'].strftime('%Y-%m-%d')
            open_price = int(row['Open'])
            high_price = int(row['High'])
            low_price = int(row['Low'])
            close_price = int(row['Close'])

            # 14분 변동폭 시뮬레이션
            range_14min = self._simulate_14min_range(row)

            # 목표 매수가 계산
            target_price = open_price + int(range_14min * self.k_value)

            # ATR 계산 (전일까지의 데이터로)
            atr = self._calculate_atr(df, idx - 1)
            atr_pct = (atr / open_price) * 100 if open_price > 0 else 0

            # 매수 수량 계산
            buy_info = self._calculate_buy_amount(atr, open_price)
            buy_qty = buy_info['qty']
            risk_level = buy_info['risk_level']
            invested_amount = buy_info['investment_amount']

            # 매수 체결 여부 판단
            # 장중 고가가 목표가를 돌파했는지 확인
            is_executed = high_price >= target_price and buy_qty > 0

            entry_price = None
            exit_price = None
            profit_loss = 0
            profit_loss_pct = 0.0

            if is_executed:
                # 매수가 = 목표가 (슬리피지 없이 가정)
                entry_price = target_price

                # 매도가 = 종가 (장마감 청산)
                exit_price = close_price

                # 손익 계산
                profit_loss = (exit_price - entry_price) * buy_qty
                profit_loss_pct = ((exit_price - entry_price) / entry_price) * 100

                cumulative_pnl += profit_loss

            # 최대 낙폭 계산
            current_capital = self.total_capital + cumulative_pnl
            if current_capital > peak_capital:
                peak_capital = current_capital
            drawdown = ((peak_capital - current_capital) / peak_capital) * 100
            if drawdown > max_drawdown:
                max_drawdown = drawdown

            # 거래 기록
            trade = TradeResult(
                date=date_str,
                open_price=open_price,
                range_14min=range_14min,
                target_price=target_price,
                entry_price=entry_price,
                exit_price=exit_price,
                atr=round(atr, 2),
                atr_pct=round(atr_pct, 2),
                risk_level=risk_level,
                buy_qty=buy_qty,
                invested_amount=int(invested_amount),
                profit_loss=profit_loss,
                profit_loss_pct=round(profit_loss_pct, 2),
                is_executed=is_executed
            )
            trades.append(trade)

        # 결과 집계
        executed_trades = [t for t in trades if t.is_executed]
        win_trades = [t for t in executed_trades if t.profit_loss > 0]
        loss_trades = [t for t in executed_trades if t.profit_loss <= 0]

        total_trades = len(executed_trades)
        win_rate = (len(win_trades) / total_trades * 100) if total_trades > 0 else 0
        avg_profit = cumulative_pnl // total_trades if total_trades > 0 else 0

        result = BacktestResult(
            symbol=self.symbol,
            symbol_name=self.symbol_name,
            start_date=trades[0].date if trades else "",
            end_date=trades[-1].date if trades else "",
            total_capital=self.total_capital,
            k_value=self.k_value,
            total_trades=total_trades,
            win_trades=len(win_trades),
            loss_trades=len(loss_trades),
            no_entry_days=len(trades) - total_trades,
            win_rate=round(win_rate, 2),
            total_profit_loss=cumulative_pnl,
            total_return_pct=round((cumulative_pnl / self.total_capital) * 100, 2),
            max_drawdown_pct=round(max_drawdown, 2),
            avg_profit_per_trade=avg_profit,
            trades=[asdict(t) for t in trades]
        )

        return result


def run_backtest(
    symbol: str,
    days: int = 30,
    total_capital: int = 3000000,
    k_value: float = 0.5
) -> Optional[Dict]:
    """
    백테스트 실행 함수 (API용)

    Args:
        symbol: 종목 코드
        days: 백테스트 기간
        total_capital: 총 투자금
        k_value: K 계수

    Returns:
        백테스트 결과 딕셔너리
    """
    backtester = Backtester(symbol, total_capital, k_value)
    result = backtester.run(days)

    if result:
        return asdict(result)
    return None


def run_k_optimization(
    symbol: str,
    days: int = 30,
    total_capital: int = 3000000,
    k_range: tuple = (0.3, 0.8),
    k_step: float = 0.1
) -> List[Dict]:
    """
    최적 K값 탐색 (그리드 서치)

    Args:
        symbol: 종목 코드
        days: 백테스트 기간
        total_capital: 총 투자금
        k_range: K값 범위 (최소, 최대)
        k_step: K값 간격

    Returns:
        각 K값별 백테스트 결과 리스트
    """
    results = []

    k_values = np.arange(k_range[0], k_range[1] + k_step, k_step)

    for k in k_values:
        k = round(k, 2)
        backtester = Backtester(symbol, total_capital, k)
        result = backtester.run(days)

        if result:
            results.append({
                'k_value': k,
                'total_return_pct': result.total_return_pct,
                'win_rate': result.win_rate,
                'total_trades': result.total_trades,
                'max_drawdown_pct': result.max_drawdown_pct,
                'total_profit_loss': result.total_profit_loss
            })

    # 수익률 기준 정렬
    results.sort(key=lambda x: x['total_return_pct'], reverse=True)

    return results
