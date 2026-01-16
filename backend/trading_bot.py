"""
자동매매 봇 로직
래리 윌리엄스 변동성 돌파 전략 + ATR 리스크 관리
멀티 종목 지원
"""
import asyncio
import os
import csv
from datetime import datetime, time as dtime
from typing import Optional, Callable, Dict, List
import random

# 한국 시간대 설정
try:
    from zoneinfo import ZoneInfo
    KST = ZoneInfo("Asia/Seoul")
except ImportError:
    # Python 3.8 이하 호환
    import pytz
    KST = pytz.timezone("Asia/Seoul")

import kis_auth
import kis_api
import logic
import config_manager
import slack_notify


class TradingBot:
    """자동매매 봇 클래스 (개별 종목용)"""

    def __init__(self, stock_code: str = None, stock_name: str = None,
                 capital: int = None, on_status_update: Optional[Callable] = None):
        self.running = False
        self.status = "대기"
        self.on_status_update = on_status_update

        # 종목 정보 (멀티 종목 지원)
        self.stock_code = stock_code
        self.stock_name = stock_name
        self.capital = capital  # 이 종목에 배분된 자본금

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
        self.buy_price: Optional[int] = None
        self.sold: bool = False
        self.sell_price: Optional[int] = None
        self.profit_loss: Optional[int] = None
        self.profit_loss_pct: Optional[float] = None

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
                "stock_code": self.stock_code,
                "stock_name": self.stock_name,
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
                "buy_price": self.buy_price,
                "sold": self.sold,
                "sell_price": self.sell_price,
                "profit_loss": self.profit_loss,
                "profit_loss_pct": self.profit_loss_pct,
                **kwargs
            })

    def get_current_time(self) -> datetime:
        """현재 시간 (테스트 모드에서는 가상 시간, 그 외에는 한국 시간)"""
        if self.test_mode and self.test_time:
            return self.test_time
        return datetime.now(KST)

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

            # 멀티 종목 모드: 생성자에서 받은 종목코드 사용
            # 단일 모드(하위 호환): config에서 읽기
            if self.stock_code:
                code = self.stock_code
            else:
                # 하위 호환: 기존 단일 종목 모드
                stock_config = config_manager.get_stock_config(self.config)
                code = stock_config['symbol']
                self.stock_code = code
                self.stock_name = stock_config.get('name', code)

            k_value = self.config['trading']['k_value']

            # 자본금: 멀티 종목이면 배분된 금액, 아니면 전체 자본
            total_capital = self.capital if self.capital else self.config['trading']['total_capital']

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

                # ===== 보유 주식 확인: 이미 보유 중이면 매도 감시 모드로 =====
                holding = kis_api.get_stock_holdings(self.token, target_code=code)
                if holding and holding.get('qty', 0) > 0:
                    self.update_status(f"📦 보유 중인 주식 발견! {holding['name']} {holding['qty']}주")
                    await asyncio.sleep(1)

                    # 장 시간 체크 (09:00 ~ 15:20) - 한국 시간 사용
                    now = datetime.now(KST)
                    market_open = now.replace(hour=9, minute=0, second=0, microsecond=0)
                    market_close = now.replace(hour=15, minute=20, second=0, microsecond=0)

                    if now < market_open or now > market_close:
                        self.update_status(
                            f"⏹ 장 시간 외입니다. (09:00 ~ 15:20)\n"
                            f"현재 한국 시간: {now.strftime('%H:%M:%S')}\n"
                            f"보유 중: {holding['name']} {holding['qty']}주 @ {holding['avg_price']:,}원\n"
                            f"장 시간에 다시 시작해주세요."
                        )
                        return

                    # 보유 정보로 상태 설정
                    self.bought = True
                    self.buy_qty = holding['qty']
                    self.buy_price = holding['avg_price']
                    self.current_price = holding['current_price']

                    # ATR 조회 (매도 감시에 필요)
                    self.atr = logic.get_daily_atr(code, self.token)
                    if self.atr is None or self.atr == 0:
                        self.atr = self.buy_price * 0.02  # 기본값 2%

                    # 14분 변동폭 조회 (익절 계산에 필요)
                    range_data = logic.get_14min_range(code, self.token)
                    self.range_14min = range_data.get('range', 0)
                    if self.range_14min == 0:
                        self.range_14min = int(self.buy_price * 0.01)  # 기본값 1%

                    self.update_status(
                        f"📈 매도 감시 모드로 전환\n"
                        f"보유: {self.buy_qty}주 @ {self.buy_price:,}원"
                    )
                    await asyncio.sleep(1)

                    # 바로 매도 감시로 이동
                    await self.monitor_sell(code, k_value)
                    return

            # ===== Phase 1: 시작 시점부터 14분간 변동폭 측정 =====
            from datetime import timedelta

            now = self.get_current_time()
            market_open = now.replace(hour=9, minute=0, second=0, microsecond=0)
            market_close = now.replace(hour=15, minute=20, second=0, microsecond=0)

            # 장 시간 체크 (09:00 ~ 15:20)
            if now < market_open or now > market_close:
                self.update_status(
                    f"⏹ 장 시간 외입니다. (09:00 ~ 15:20)\n"
                    f"현재 한국 시간: {now.strftime('%Y-%m-%d %H:%M:%S')}"
                )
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
                        self.buy_price = self.current_price
                        self.update_status(
                            f"✅ 매수 완료! {self.buy_qty}주 @ {self.current_price:,}원\n"
                            f"ATR: {self.atr_pct:.2f}% | {self.risk_level}",
                            bought=True
                        )

                        # 로그 기록
                        self.write_trade_log(code, self.current_price, self.buy_qty, self.atr)

                        # Slack 알림
                        try:
                            slack_notify.notify_buy(
                                self.stock_name, code,
                                self.current_price, self.buy_qty,
                                self.target_price
                            )
                        except Exception as e:
                            print(f"Slack 알림 실패: {e}")

                        # Phase 4로 이동 (매도 감시)
                        break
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

            # ===== Phase 4: 매도 감시 (매수 완료 후) =====
            if self.bought and self.running:
                await self.monitor_sell(code, k_value)

        except Exception as e:
            self.update_status(f"❌ 오류 발생: {str(e)}")
            try:
                slack_notify.notify_error(f"{self.stock_name}({code}): {str(e)}")
            except:
                pass

        finally:
            self.running = False
            if not self.bought:
                self.update_status("⏹ 매매 종료 (매수 없음)")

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

    async def execute_sell(self, code: str, qty: int) -> bool:
        """매도 실행"""
        if self.test_mode:
            await asyncio.sleep(0.5)
            return True
        else:
            result = kis_api.sell_market_order(code, qty, self.token)
            return result.get('rt_cd') == '0'

    async def monitor_sell(self, code: str, k_value: float):
        """
        매도 감시 루프 (래리 윌리엄스 전략)

        매도 조건:
        1. 손절: ATR × 2 손실 발생 시
        2. 익절: 설정에 따라
           - range: 매수가 + (14분 변동폭 × M)
           - fixed: 매수가 × (1 + 목표%)
        3. 장 마감 전 청산 (15:20 이후 강제 매도)
        """
        FORCE_SELL_HOUR = 15
        FORCE_SELL_MINUTE = 20

        # 손절가 계산: 매수가 - (ATR × 2)
        stop_loss_amount = int(self.atr * 2)
        stop_loss_price = self.buy_price - stop_loss_amount

        # 익절가 계산: 설정에 따라 다르게 계산
        take_profit_type = self.config.get('trading', {}).get('take_profit_type', 'range')
        take_profit_multiplier = self.config.get('trading', {}).get('take_profit_multiplier', 1.0)
        take_profit_pct = self.config.get('trading', {}).get('take_profit_pct', 3.0)

        if take_profit_type == 'fixed':
            # 고정 % 방식: 매수가 × (1 + 목표%)
            take_profit_amount = int(self.buy_price * (take_profit_pct / 100))
            take_profit_price = self.buy_price + take_profit_amount
            tp_desc = f"+{take_profit_pct}%"
        else:
            # 변동폭 비례 방식: 매수가 + (14분 변동폭 × M)
            take_profit_amount = int(self.range_14min * take_profit_multiplier)
            take_profit_price = self.buy_price + take_profit_amount
            tp_desc = f"변동폭×{take_profit_multiplier}"

        self.update_status(
            f"📈 보유 중: {self.buy_qty}주 @ {self.buy_price:,}원\n"
            f"손절가: {stop_loss_price:,}원 (ATR×2: -{stop_loss_amount:,}원)\n"
            f"익절가: {take_profit_price:,}원 ({tp_desc}: +{take_profit_amount:,}원)\n"
            f"청산: {FORCE_SELL_HOUR}:{FORCE_SELL_MINUTE:02d}"
        )

        while self.running and not self.sold:
            now = self.get_current_time()

            # 강제 청산 시간 체크 (15:20)
            force_sell_time = now.replace(hour=FORCE_SELL_HOUR, minute=FORCE_SELL_MINUTE, second=0)

            # 현재가 조회
            if self.test_mode:
                self.current_price = self.get_test_price()
                self.advance_test_time(1)
            else:
                self.current_price = logic.get_current_price(code, self.token)

            if self.current_price is None:
                await asyncio.sleep(1)
                continue

            # 손익 계산
            self.profit_loss = (self.current_price - self.buy_price) * self.buy_qty
            self.profit_loss_pct = ((self.current_price - self.buy_price) / self.buy_price) * 100

            # 매도 조건 체크
            should_sell = False
            sell_reason = ""

            # 1. 손절: 현재가 <= 손절가 (ATR × 2 손실)
            if self.current_price <= stop_loss_price:
                should_sell = True
                sell_reason = f"🛑 손절 (ATR×2: {self.current_price:,}원 <= {stop_loss_price:,}원)"

            # 2. 익절: 현재가 >= 익절가
            elif self.current_price >= take_profit_price:
                should_sell = True
                sell_reason = f"🎯 익절 ({self.current_price:,}원 >= {take_profit_price:,}원)"

            # 3. 강제 청산 시간
            elif now >= force_sell_time:
                should_sell = True
                sell_reason = f"⏰ 장 마감 전 청산 ({FORCE_SELL_HOUR}:{FORCE_SELL_MINUTE:02d})"

            if should_sell:
                self.update_status(f"💰 매도 실행 중... ({sell_reason})")

                success = await self.execute_sell(code, self.buy_qty)

                if success:
                    self.sold = True
                    self.sell_price = self.current_price

                    # 최종 손익 계산
                    self.profit_loss = (self.sell_price - self.buy_price) * self.buy_qty
                    self.profit_loss_pct = ((self.sell_price - self.buy_price) / self.buy_price) * 100

                    result_emoji = "📈" if self.profit_loss >= 0 else "📉"
                    self.update_status(
                        f"{result_emoji} 매도 완료!\n"
                        f"매수: {self.buy_price:,}원 → 매도: {self.sell_price:,}원\n"
                        f"손익: {self.profit_loss:,}원 ({self.profit_loss_pct:+.2f}%)\n"
                        f"사유: {sell_reason}",
                        sold=True
                    )

                    # 매도 로그 기록
                    self.write_sell_log(code, self.sell_price, self.buy_qty, sell_reason)

                    # Slack 알림
                    try:
                        slack_notify.notify_sell(
                            self.stock_name, code,
                            self.buy_price, self.sell_price,
                            self.buy_qty, sell_reason
                        )
                    except Exception as e:
                        print(f"Slack 알림 실패: {e}")
                else:
                    self.update_status("❌ 매도 실패")

                break

            # 상태 업데이트
            pl_emoji = "📈" if self.profit_loss >= 0 else "📉"
            remaining_to_close = (force_sell_time - now).total_seconds() / 60

            self.update_status(
                f"{pl_emoji} 보유 중: {self.buy_qty}주 @ {self.buy_price:,}원\n"
                f"현재가: {self.current_price:,}원 | 손익: {self.profit_loss:,}원 ({self.profit_loss_pct:+.2f}%)\n"
                f"손절: {stop_loss_price:,}원 | 익절: {take_profit_price:,}원\n"
                f"청산까지: {remaining_to_close:.0f}분"
            )

            await asyncio.sleep(1 if self.test_mode else 3)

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

    def write_sell_log(self, code: str, sell_price: int, qty: int, reason: str):
        """매도 로그 CSV 기록"""
        log_file = os.path.join(os.path.dirname(os.path.dirname(__file__)), "trade_log.csv")

        now = self.get_current_time()

        with open(log_file, 'a', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            writer.writerow([
                now.strftime('%Y-%m-%d'),
                now.strftime('%H:%M:%S'),
                code,
                f"매도:{sell_price}",
                qty,
                f"손익:{self.profit_loss}({self.profit_loss_pct:+.2f}%)"
            ])

    def stop(self):
        """매매 중지"""
        self.running = False
        self.update_status("⏹ 중지됨")


# ===== 멀티 봇 매니저 =====

class MultiBotManager:
    """
    멀티 종목 봇 매니저
    여러 종목의 봇을 병렬로 관리합니다.
    """

    def __init__(self, on_status_update: Optional[Callable] = None):
        self.bots: Dict[str, TradingBot] = {}  # {종목코드: TradingBot}
        self.tasks: Dict[str, asyncio.Task] = {}  # {종목코드: asyncio.Task}
        self.on_status_update = on_status_update
        self.running = False
        self.token = None

    def get_all_statuses(self) -> Dict[str, dict]:
        """모든 봇의 상태 반환"""
        statuses = {}
        for code, bot in self.bots.items():
            statuses[code] = {
                "stock_code": bot.stock_code,
                "stock_name": bot.stock_name,
                "status": bot.status,
                "current_price": bot.current_price,
                "target_price": bot.target_price,
                "open_price": bot.open_price,
                "range_14min": bot.range_14min,
                "atr": bot.atr,
                "atr_pct": bot.atr_pct,
                "risk_level": bot.risk_level,
                "buy_qty": bot.buy_qty,
                "bought": bot.bought,
                "buy_price": bot.buy_price,
                "sold": bot.sold,
                "sell_price": bot.sell_price,
                "profit_loss": bot.profit_loss,
                "profit_loss_pct": bot.profit_loss_pct,
                "running": bot.running
            }
        return statuses

    def get_status(self, stock_code: str) -> Optional[dict]:
        """특정 종목의 상태 반환"""
        if stock_code in self.bots:
            bot = self.bots[stock_code]
            return {
                "stock_code": bot.stock_code,
                "stock_name": bot.stock_name,
                "status": bot.status,
                "current_price": bot.current_price,
                "target_price": bot.target_price,
                "open_price": bot.open_price,
                "range_14min": bot.range_14min,
                "atr": bot.atr,
                "atr_pct": bot.atr_pct,
                "risk_level": bot.risk_level,
                "buy_qty": bot.buy_qty,
                "bought": bot.bought,
                "buy_price": bot.buy_price,
                "sold": bot.sold,
                "sell_price": bot.sell_price,
                "profit_loss": bot.profit_loss,
                "profit_loss_pct": bot.profit_loss_pct,
                "running": bot.running
            }
        return None

    def _on_bot_status_update(self, state: dict):
        """개별 봇의 상태 업데이트 콜백"""
        if self.on_status_update:
            # 전체 상태를 함께 전달
            self.on_status_update({
                "type": "bot_update",
                "stock_code": state.get("stock_code"),
                "state": state,
                "all_statuses": self.get_all_statuses()
            })

    async def start(self):
        """모든 활성 종목에 대해 봇 시작"""
        self.running = True

        # 설정 로드
        config = config_manager.load_config()
        enabled_stocks = config_manager.get_enabled_stocks(config)

        if not enabled_stocks:
            print("[MultiBotManager] 활성화된 종목이 없습니다.")
            return

        # 토큰 발급 (한 번만)
        test_mode = config.get('trading', {}).get('test_mode', False)
        if not test_mode:
            self.token = kis_auth.auth()
            if not self.token:
                print("[MultiBotManager] 인증 실패")
                return

        print(f"[MultiBotManager] {len(enabled_stocks)}개 종목 시작")

        # Slack 매매 시작 알림
        try:
            slack_notify.notify_trading_start(enabled_stocks)
        except Exception as e:
            print(f"Slack 알림 실패: {e}")

        # 각 종목별 봇 생성 및 시작
        for stock in enabled_stocks:
            code = stock['symbol']
            name = stock['name']
            # 종목별 자본금 (개별 설정 or 균등 배분)
            stock_capital = config_manager.get_stock_capital(config, code)

            # 봇 생성
            bot = TradingBot(
                stock_code=code,
                stock_name=name,
                capital=stock_capital,
                on_status_update=self._on_bot_status_update
            )

            # 토큰 공유 (실전 모드)
            if self.token:
                bot.token = self.token

            self.bots[code] = bot

            # 비동기 태스크로 실행
            task = asyncio.create_task(bot.run())
            self.tasks[code] = task

            print(f"[MultiBotManager] {name}({code}) 봇 시작, 자본금: {stock_capital:,}원")

        # 모든 태스크 완료 대기
        if self.tasks:
            await asyncio.gather(*self.tasks.values(), return_exceptions=True)

    async def start_single(self, stock_code: str) -> dict:
        """단일 종목 봇 시작"""
        # 이미 실행 중이면 거부
        if stock_code in self.bots and self.bots[stock_code].running:
            return {
                "success": False,
                "message": f"{stock_code}는 이미 실행 중입니다."
            }

        # 설정 로드
        config = config_manager.load_config()
        enabled_stocks = config_manager.get_enabled_stocks(config)

        # 해당 종목 찾기
        stock = None
        for s in enabled_stocks:
            if s['symbol'] == stock_code:
                stock = s
                break

        if not stock:
            return {
                "success": False,
                "message": f"{stock_code}는 활성화된 종목이 아닙니다."
            }

        # 토큰 확인
        test_mode = config.get('trading', {}).get('test_mode', False)
        if not test_mode and not self.token:
            self.token = kis_auth.auth()
            if not self.token:
                return {
                    "success": False,
                    "message": "인증 실패"
                }

        # 종목별 자본금
        stock_capital = config_manager.get_stock_capital(config, stock_code)

        # 봇 생성
        bot = TradingBot(
            stock_code=stock_code,
            stock_name=stock['name'],
            capital=stock_capital,
            on_status_update=self._on_bot_status_update
        )

        if self.token:
            bot.token = self.token

        self.bots[stock_code] = bot
        self.running = True

        # 비동기 태스크로 실행
        task = asyncio.create_task(bot.run())
        self.tasks[stock_code] = task

        print(f"[MultiBotManager] {stock['name']}({stock_code}) 개별 시작, 자본금: {stock_capital:,}원")

        return {
            "success": True,
            "message": f"{stock['name']}({stock_code}) 봇이 시작되었습니다.",
            "capital": stock_capital
        }

    async def stop_single(self, stock_code: str) -> dict:
        """단일 종목 봇 중지"""
        if stock_code not in self.bots:
            return {
                "success": False,
                "message": f"{stock_code}는 실행 중이 아닙니다."
            }

        bot = self.bots[stock_code]
        stock_name = bot.stock_name
        bot.stop()

        # 태스크 취소
        if stock_code in self.tasks:
            task = self.tasks[stock_code]
            if not task.done():
                task.cancel()
                try:
                    await task
                except asyncio.CancelledError:
                    pass
            del self.tasks[stock_code]

        del self.bots[stock_code]

        # 모든 봇이 중지되면 running = False
        if not self.bots:
            self.running = False

        print(f"[MultiBotManager] {stock_name}({stock_code}) 개별 중지")

        return {
            "success": True,
            "message": f"{stock_name}({stock_code}) 봇이 중지되었습니다."
        }

    async def add_stock(self, stock_code: str, stock_name: str) -> dict:
        """
        동적으로 새 종목 추가 및 봇 시작
        런타임 중 새 종목을 추가하면 해당 종목만 독립적인 루프로 실행됩니다.
        (시가 기록 → 14분 변동폭 → 매수 감시 → 매도 감시)
        """
        # 이미 실행 중인 종목이면 거부
        if stock_code in self.bots and self.bots[stock_code].running:
            return {
                "success": False,
                "message": f"{stock_name}({stock_code})은 이미 실행 중입니다."
            }

        # 설정 로드
        config = config_manager.load_config()
        test_mode = config.get('trading', {}).get('test_mode', False)

        # 토큰 확인 (실전 모드)
        if not test_mode and not self.token:
            self.token = kis_auth.auth()
            if not self.token:
                return {
                    "success": False,
                    "message": "인증 실패"
                }

        # 현재 활성 종목 수 + 1로 자본금 재계산
        current_running = self.get_running_count()
        total_capital = config['trading']['total_capital']
        new_capital_per_stock = int(total_capital / (current_running + 1))

        print(f"[MultiBotManager] 동적 추가: {stock_name}({stock_code}), 배정 자본: {new_capital_per_stock:,}원")

        # 새 봇 생성
        bot = TradingBot(
            stock_code=stock_code,
            stock_name=stock_name,
            capital=new_capital_per_stock,
            on_status_update=self._on_bot_status_update
        )

        # 토큰 공유 (실전 모드)
        if self.token:
            bot.token = self.token

        self.bots[stock_code] = bot

        # 비동기 태스크로 실행 (독립 루프)
        task = asyncio.create_task(bot.run())
        self.tasks[stock_code] = task

        print(f"[MultiBotManager] {stock_name}({stock_code}) 봇 동적 시작 완료")

        return {
            "success": True,
            "message": f"{stock_name}({stock_code}) 봇이 시작되었습니다.",
            "capital_per_stock": new_capital_per_stock
        }

    async def remove_stock(self, stock_code: str) -> dict:
        """
        실행 중인 종목 제거 및 봇 중지
        """
        if stock_code not in self.bots:
            return {
                "success": False,
                "message": f"{stock_code}는 실행 중이 아닙니다."
            }

        bot = self.bots[stock_code]
        bot.stop()

        # 태스크 취소
        if stock_code in self.tasks:
            task = self.tasks[stock_code]
            if not task.done():
                task.cancel()
                try:
                    await task
                except asyncio.CancelledError:
                    pass
            del self.tasks[stock_code]

        stock_name = bot.stock_name
        del self.bots[stock_code]

        print(f"[MultiBotManager] {stock_name}({stock_code}) 봇 제거 완료")

        return {
            "success": True,
            "message": f"{stock_name}({stock_code}) 봇이 중지되었습니다."
        }

    async def stop(self):
        """모든 봇 중지"""
        self.running = False

        # 모든 봇 중지 요청
        for code, bot in self.bots.items():
            bot.stop()
            print(f"[MultiBotManager] {bot.stock_name}({code}) 봇 중지 요청")

        # 태스크 취소
        for code, task in self.tasks.items():
            if not task.done():
                task.cancel()
                try:
                    await task
                except asyncio.CancelledError:
                    pass

        self.bots.clear()
        self.tasks.clear()

        # 매매 종료 알림
        try:
            slack_notify.notify_trading_stop()
        except Exception as e:
            print(f"Slack 알림 실패: {e}")

    def stop_sync(self):
        """동기 중지 (API 호출용)"""
        self.running = False
        for code, bot in self.bots.items():
            bot.stop()

    def is_running(self) -> bool:
        """실행 중인 봇이 있는지 확인"""
        return any(bot.running for bot in self.bots.values())

    def get_running_count(self) -> int:
        """실행 중인 봇 수"""
        return sum(1 for bot in self.bots.values() if bot.running)


# ===== 전역 인스턴스 =====

# 단일 봇 인스턴스 (하위 호환)
_bot_instance: Optional[TradingBot] = None

# 멀티 봇 매니저 인스턴스
_manager_instance: Optional[MultiBotManager] = None


def get_bot() -> TradingBot:
    """(하위 호환) 단일 봇 인스턴스 반환"""
    global _bot_instance
    if _bot_instance is None:
        _bot_instance = TradingBot()
    return _bot_instance


def create_new_bot(on_status_update: Optional[Callable] = None) -> TradingBot:
    """(하위 호환) 새 단일 봇 인스턴스 생성"""
    global _bot_instance
    _bot_instance = TradingBot(on_status_update=on_status_update)
    return _bot_instance


def get_manager() -> MultiBotManager:
    """멀티 봇 매니저 인스턴스 반환"""
    global _manager_instance
    if _manager_instance is None:
        _manager_instance = MultiBotManager()
    return _manager_instance


def create_new_manager(on_status_update: Optional[Callable] = None) -> MultiBotManager:
    """새 멀티 봇 매니저 인스턴스 생성"""
    global _manager_instance
    _manager_instance = MultiBotManager(on_status_update)
    return _manager_instance
