"""
Slack 알림 모듈
매매 이벤트 발생 시 웹훅으로 알림 전송
"""
import requests
import json
import os
import toml
from datetime import datetime


def _load_slack_webhook_url():
    """secrets.toml에서 Slack 웹훅 URL 로드"""
    secrets_dir = os.environ.get('SECRETS_DIR')
    if secrets_dir:
        secrets_path = os.path.join(secrets_dir, '.streamlit', 'secrets.toml')
    else:
        secrets_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), '.streamlit', 'secrets.toml')

    try:
        secrets = toml.load(secrets_path)
        return secrets.get('SLACK_WEBHOOK_URL', '')
    except Exception as e:
        print(f"Slack 웹훅 URL 로드 실패: {e}")
        return ''


SLACK_WEBHOOK_URL = _load_slack_webhook_url()


def send_slack_message(message: str, color: str = "#36a64f"):
    """Slack 웹훅으로 메시지 전송"""
    try:
        payload = {
            "attachments": [
                {
                    "color": color,
                    "text": message,
                    "footer": "주식 자동매매 시스템",
                    "ts": datetime.now().timestamp()
                }
            ]
        }
        response = requests.post(
            SLACK_WEBHOOK_URL,
            data=json.dumps(payload),
            headers={"Content-Type": "application/json"},
            timeout=10
        )
        return response.status_code == 200
    except Exception as e:
        print(f"Slack 알림 전송 실패: {e}")
        return False


def notify_trading_start(stocks: list):
    """매매 시작 알림"""
    stock_names = ", ".join([s.get("name", s.get("symbol", "")) for s in stocks])
    message = f"🚀 *매매 시작*\n종목: {stock_names}\n시간: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
    send_slack_message(message, "#2196F3")


def notify_buy(stock_name: str, stock_code: str, price: int, qty: int, target_price: int):
    """매수 체결 알림"""
    total = price * qty
    message = (
        f"📈 *매수 체결*\n"
        f"종목: {stock_name} ({stock_code})\n"
        f"매수가: {price:,}원\n"
        f"수량: {qty}주\n"
        f"총액: {total:,}원\n"
        f"목표가: {target_price:,}원\n"
        f"시간: {datetime.now().strftime('%H:%M:%S')}"
    )
    send_slack_message(message, "#4CAF50")


def notify_sell(stock_name: str, stock_code: str, buy_price: int, sell_price: int, qty: int, reason: str):
    """매도 체결 알림"""
    profit = (sell_price - buy_price) * qty
    profit_pct = ((sell_price - buy_price) / buy_price) * 100

    if profit >= 0:
        emoji = "💰"
        color = "#4CAF50"
    else:
        emoji = "📉"
        color = "#F44336"

    message = (
        f"{emoji} *매도 체결 ({reason})*\n"
        f"종목: {stock_name} ({stock_code})\n"
        f"매수가: {buy_price:,}원\n"
        f"매도가: {sell_price:,}원\n"
        f"수량: {qty}주\n"
        f"손익: {profit:+,}원 ({profit_pct:+.2f}%)\n"
        f"시간: {datetime.now().strftime('%H:%M:%S')}"
    )
    send_slack_message(message, color)


def notify_trading_stop(total_profit: int = None):
    """매매 종료 알림"""
    message = f"🔔 *매매 종료*\n시간: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
    if total_profit is not None:
        message += f"\n총 손익: {total_profit:+,}원"
    send_slack_message(message, "#9E9E9E")


def notify_error(error_msg: str):
    """에러 알림"""
    message = f"⚠️ *오류 발생*\n{error_msg}\n시간: {datetime.now().strftime('%H:%M:%S')}"
    send_slack_message(message, "#FF9800")
