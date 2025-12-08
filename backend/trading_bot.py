"""
자동매매 봇 로직
래리 윌리엄스 변동성 돌파 전략 + ATR 리스크 관리
"""
import asyncio
import os
import csv
from datetime import datetime, time as dtime
from typing import Optional, Callable
import random

import kis_auth
import kis_api
import logic
import config_manager


class TradingBot:
    """자동매매 봇 클래스"""

    def __init__(self, on_status_update: Optional[Callable] = None):
        self.running = False
        self.status = "대기"
        self.on_status_update = on_status_update

        # 매매 상태
        self.current_price: Optional[int] = None
        self.target_price: Optional[int] = None
        self.open_price: Optional[int] = None
        self.range_14min: Optional[int] = None
        self.atr: Optional[float] = None
        self.atr_pct: Optional[float] = None
        self.risk_level: Optional[str] = None
        self.buy_qty: int = 0
        self.bought: bool = False

        # 설정
        self.config = None
        self.token = None

        # 테스트 모드
        self.test_mode = False
        self.test_time: Optional[datetime] = None
        self.test_price_base: int = 50000

    def update_status(self, status: str, **kwargs):
        """상태 업데이트 및 콜백 호출"""
        self.status = status
        if self.on_status_update:
            self.on_status_update({
                "status": status,
                "current_price": self.current_price,
                "target_price": self.target_price,
                "open_price": self.open_price,
                "range_14min": self.range_14min,
                "atr": self.atr,
                "atr_pct": self.atr_pct,
                "risk_level": self.risk_level,
                "buy_qty": self.buy_qty,
                "bought": self.bought,
                **kwargs
            })

    def get_current_time(self) -> datetime:
        """현재 시간 (테스트 모드에서는 가상 시간)"""
        if self.test_mode and self.test_time:
            return self.test_time
        return datetime.now()

    def advance_test_time(self, minutes: int = 1):
        """테스트 모드에서 시간 진행"""
        if self.test_mode and self.test_time:
            from datetime import timedelta
            self.test_time = self.test_time + timedelta(minutes=minutes)

    def get_test_price(self) -> int:
        """테스트 모드에서 가상 가격 생성"""
        now = self.get_current_time()

        # 시가 설정 (09:00 기준)
        if self.open_price is None:
            self.open_price = self.test_price_base

        # 시간에 따른 가격 변동 시뮬레이션
        minutes_since_open = (now.hour - 9) * 60 + now.minute

        # 변동폭 (14분 내에서는 ±2% 범위)
        if minutes_since_open <= 14:
            # 14분 동안 점진적 상승 시뮬레이션
            variation = int(self.open_price * 0.02 * (minutes_since_open / 14))
            noise = random.randint(-100, 200)
            price = self.open_price + variation + noise
        else:
            # 14분 이후: 돌파 시뮬레이션 (70% 확률로 목표가 돌파)
            if self.target_price and random.random() < 0.7:
                price = self.target_price + random.randint(100, 500)
            else:
                price = self.open_price + random.randint(-500, 1000)

        return max(price, 1000)  # 최소가 보장

    def get_test_14min_range(self) -> dict:
        """테스트 모드에서 14분 변동폭 생성"""
        now = self.get_current_time()

        if self.open_price is None:
            self.open_price = self.test_price_base

        # 14분 변동폭 = 시가의 약 2~4%
        range_pct = random.uniform(0.02, 0.04)
        range_value = int(self.open_price * range_pct)

        high = self.open_price + int(range_value * 0.6)
        low = self.open_price - int(range_value * 0.4)

        # 09:14 이전/이후 상태 결정
        market_open = now.replace(hour=9, minute=0, second=0)
        range_end = now.replace(hour=9, minute=14, second=0)

        if now < market_open:
            status = 'pre_market'
        elif now <= range_end:
            status = 'ongoing'
        else:
            status = 'closed'

        return {
            'high': high,
            'low': low,
            'range': range_value,
            'status': status
        }

    def get_test_atr(self) -> float:
        """테스트 모드에서 ATR 생성"""
        # ATR = 시가의 약 1~3%
        atr_pct = random.uniform(0.01, 0.03)
        return self.test_price_base * atr_pct

    async def run(self):
        """자동매매 메인 루프"""
        self.running = True
        self.bought = False

        try:
            # 설정 로드
            self.config = config_manager.load_config()
            self.test_mode = self.config.get('trading', {}).get('test_mode', False)

            code = self.config['stock']['symbol']
            k_value = self.config['trading']['k_value']
            total_capital = self.config['trading']['total_capital']

            # 테스트 모드 초기화
            if self.test_mode:
                self.test_time = datetime.now().replace(hour=9, minute=0, second=0)
                self.test_price_base = 50000
                self.update_status("🛠 테스트 모드 시작")
                await asyncio.sleep(1)
            else:
                # 실전 모드: 토큰 발급
                self.token = kis_auth.auth()
                if not self.token:
                    self.update_status("❌ 인증 실패")
                    return

            # ===== Phase 1: 시작 시점부터 14분간 변동폭 측정 =====
            from datetime import timedelta

            now = self.get_current_time()
            market_close = now.replace(hour=15, minute=20, second=0)

            # 장 마감 후 시작 체크
            if now > market_close:
                self.update_status("⏹ 장 마감 후입니다. 내일 다시 시도해주세요.")
                return

            # 시작 시점 기록 및 14분 후 종료 시점 계산
            start_time = now
            range_end_time = start_time + timedelta(minutes=14)

            # 최초 시가 기록
            if self.test_mode:
                self.current_price = self.get_test_price()
            else:
                self.current_price = logic.get_current_price(code, self.token)

            self.open_price = self.current_price
            self.update_status(f"📌 시가 기록: {self.open_price:,}원")
            await asyncio.sleep(1)

            # 14분 변동폭 측정용 변수
            high_price = self.open_price
            low_price = self.open_price

            self.update_status("⏳ 14분 변동폭 측정 시작...")

            # 14분간 고가/저가 추적
            while self.running:
                now = self.get_current_time()

                # 14분 경과 체크
                if now >= range_end_time:
                    break

                # 현재가 조회
                if self.test_mode:
                    self.current_price = self.get_test_price()
                    self.advance_test_time(1)
                else:
                    self.current_price = logic.get_current_price(code, self.token)

                if self.current_price:
                    # 고가/저가 업데이트
                    if self.current_price > high_price:
                        high_price = self.current_price
                    if self.current_price < low_price:
                        low_price = self.current_price

                    # 현재 변동폭
                    self.range_14min = high_price - low_price

                    # 임시 목표가 계산
                    self.target_price = int(self.open_price + (self.range_14min * k_value))

                    # 남은 시간 계산
                    remaining_seconds = (range_end_time - now).total_seconds()
                    remaining_min = int(remaining_seconds // 60)
                    remaining_sec = int(remaining_seconds % 60)

                    self.update_status(
                        f"📊 변동폭 측정 중... (남은 시간: {remaining_min}분 {remaining_sec}초)\n"
                        f"고가: {high_price:,}원 / 저가: {low_price:,}원 / 변동폭: {self.range_14min:,}원"
                    )

                await asyncio.sleep(1 if self.test_mode else 2)

            if not self.running:
                return

            # 14분 변동폭 확정
            self.range_14min = high_price - low_price

            # ===== Phase 2: 전략 수립 =====
            # ATR 조회
            if self.test_mode:
                self.atr = self.get_test_atr()
            else:
                self.atr = logic.get_daily_atr(code, self.token)

            # 데이터 검증
            if self.open_price is None or self.open_price == 0:
                self.update_status("❌ 시가 데이터를 가져올 수 없습니다.")
                return

            if self.range_14min is None or self.range_14min == 0:
                self.update_status("❌ 14분 변동폭이 0입니다. 가격 변동이 없습니다.")
                return

            # 목표가 확정
            self.target_price = int(self.open_price + (self.range_14min * k_value))

            # ATR 기반 매수 수량 계산
            buy_info = logic.calculate_buy_amount(total_capital, self.atr, self.current_price)
            self.buy_qty = buy_info['qty']
            self.atr_pct = buy_info['atr_pct']
            self.risk_level = buy_info['risk_level']

            self.update_status(
                f"✅ 전략 수립 완료! 목표가: {self.target_price:,}원",
                strategy_ready=True
            )

            # 매수 불가 조건 체크
            if self.buy_qty == 0:
                self.update_status(f"⚠️ 매수 불가: {self.risk_level}")
                return

            await asyncio.sleep(1 if self.test_mode else 2)

            # ===== Phase 3: 돌파 감시 (09:14 이후) =====
            self.update_status(f"👀 돌파 감시 중... (목표가: {self.target_price:,}원)")

            while self.running and not self.bought:
                now = self.get_current_time()

                # 장 마감 체크 (15:20 이후 종료)
                market_close = now.replace(hour=15, minute=20, second=0)
                if now > market_close:
                    self.update_status("🔔 장 마감 - 오늘 매매 종료")
                    break

                # 현재가 조회
                if self.test_mode:
                    self.current_price = self.get_test_price()
                    self.advance_test_time(1)
                else:
                    self.current_price = logic.get_current_price(code, self.token)

                if self.current_price is None:
                    await asyncio.sleep(1)
                    continue

                # 돌파 체크: 현재가 >= 목표가
                if self.current_price >= self.target_price:
                    self.update_status(f"🚀 돌파! 매수 실행 중... ({self.current_price:,}원 >= {self.target_price:,}원)")

                    # 매수 실행
                    success = await self.execute_buy(code, self.buy_qty, self.current_price)

                    if success:
                        self.bought = True
                        self.update_status(
                            f"✅ 매수 완료! {self.buy_qty}주 @ {self.current_price:,}원",
                            bought=True
                        )

                        # 로그 기록
                        self.write_trade_log(code, self.current_price, self.buy_qty, self.atr)
                    else:
                        self.update_status("❌ 매수 실패")

                    break

                # 상태 업데이트
                diff = self.target_price - self.current_price
                diff_pct = (diff / self.target_price) * 100
                self.update_status(
                    f"👀 감시 중: {self.current_price:,}원 (목표까지 {diff:,}원, {diff_pct:.2f}%)"
                )

                await asyncio.sleep(0.5 if self.test_mode else 2)

        except Exception as e:
            self.update_status(f"❌ 오류 발생: {str(e)}")

        finally:
            self.running = False
            if not self.bought:
                self.update_status("⏹ 매매 종료")

    async def execute_buy(self, code: str, qty: int, price: int) -> bool:
        """매수 실행"""
        if self.test_mode:
            # 테스트 모드: 실제 주문 없이 성공 처리
            await asyncio.sleep(0.5)
            return True
        else:
            # 실전 모드: 실제 주문
            result = kis_api.buy_market_order(code, qty, self.token)
            return result.get('rt_cd') == '0'

    def write_trade_log(self, code: str, price: int, qty: int, atr: float):
        """매매 로그 CSV 기록"""
        log_file = os.path.join(os.path.dirname(os.path.dirname(__file__)), "trade_log.csv")

        now = self.get_current_time()

        # 파일 존재 여부 확인
        file_exists = os.path.isfile(log_file)

        with open(log_file, 'a', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)

            # 헤더 작성 (파일이 없을 때만)
            if not file_exists:
                writer.writerow(['매수일자', '매수시간', '종목코드', '매수가격', '매수수량', 'ATR변동성'])

            writer.writerow([
                now.strftime('%Y-%m-%d'),
                now.strftime('%H:%M:%S'),
                code,
                price,
                qty,
                round(atr, 2)
            ])

    def stop(self):
        """매매 중지"""
        self.running = False
        self.update_status("⏹ 중지됨")


# 전역 봇 인스턴스
_bot_instance: Optional[TradingBot] = None


def get_bot() -> TradingBot:
    """봇 인스턴스 반환"""
    global _bot_instance
    if _bot_instance is None:
        _bot_instance = TradingBot()
    return _bot_instance


def create_new_bot(on_status_update: Optional[Callable] = None) -> TradingBot:
    """새 봇 인스턴스 생성"""
    global _bot_instance
    _bot_instance = TradingBot(on_status_update)
    return _bot_instance
