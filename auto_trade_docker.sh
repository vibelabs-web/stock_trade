#!/bin/bash

# ============================================
# Docker 환경용 자동매매 스크립트
# 크론탭/launchd에서 오전 8:55에 실행
# Docker 컨테이너가 이미 실행 중이라고 가정
# ============================================

PROJECT_DIR="/Volumes/Database/Project/stock_trade"
LOG_DIR="$PROJECT_DIR/logs"
LOG_FILE="$LOG_DIR/auto_trade_$(date +%Y%m%d).log"
BACKEND_URL="http://localhost:8100"

log() {
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] $1" | tee -a "$LOG_FILE"
}

mkdir -p "$LOG_DIR"

log "=========================================="
log "Docker 자동매매 시스템 시작"
log "=========================================="

# 주말 체크
DAY_OF_WEEK=$(date +%u)
if [ "$DAY_OF_WEEK" -eq 6 ] || [ "$DAY_OF_WEEK" -eq 7 ]; then
    log "주말입니다. 매매를 실행하지 않습니다."
    exit 0
fi

# 공휴일 체크
HOLIDAYS_FILE="$PROJECT_DIR/holidays.txt"
TODAY=$(date +%Y-%m-%d)
if [ -f "$HOLIDAYS_FILE" ] && grep -q "$TODAY" "$HOLIDAYS_FILE"; then
    log "공휴일입니다 ($TODAY). 매매를 실행하지 않습니다."
    exit 0
fi

cd "$PROJECT_DIR"

# Docker 컨테이너 상태 확인
log "Docker 컨테이너 상태 확인..."
if ! docker compose ps | grep -q "stock-backend.*Up"; then
    log "백엔드 컨테이너가 실행 중이 아닙니다. 시작합니다..."
    docker compose up -d >> "$LOG_FILE" 2>&1
    sleep 10
fi

# 서버 상태 확인
log "백엔드 서버 상태 확인..."
for i in {1..30}; do
    if curl -s "$BACKEND_URL/api/health" > /dev/null 2>&1; then
        log "서버 준비 완료!"
        break
    fi
    sleep 1
done

if ! curl -s "$BACKEND_URL/api/health" > /dev/null 2>&1; then
    log "ERROR: 서버 연결 실패!"
    exit 1
fi

# 토큰 발급
log "인증 토큰 발급..."
TOKEN_RESPONSE=$(curl -s -X POST "$BACKEND_URL/api/auth/token")
log "토큰 응답: $TOKEN_RESPONSE"

# 장 시작 시간까지 대기 (09:00)
CURRENT_HOUR=$(date +%H)
if [ "$CURRENT_HOUR" -lt 9 ]; then
    log "장 시작 시간(09:00)까지 대기..."
    while [ "$(date +%H%M)" -lt "0900" ]; do
        sleep 30
    done
    log "09:00 도달!"
fi

# 매매 시작
log "매매 시작 API 호출..."
START_RESPONSE=$(curl -s -X POST "$BACKEND_URL/api/trading/start")
log "매매 시작 응답: $START_RESPONSE"

sleep 5
STATUS_RESPONSE=$(curl -s "$BACKEND_URL/api/trading/status")
log "매매 상태: $STATUS_RESPONSE"

log "=========================================="
log "자동매매가 시작되었습니다!"
log "=========================================="

# 장 마감까지 모니터링 (15:30까지)
while true; do
    CURRENT_TIME=$(date +%H%M)

    if [ "$CURRENT_TIME" -ge "1530" ]; then
        log "장 마감 시간 도달 (15:30)"
        break
    fi

    # 10분마다 상태 로깅
    if [ $(($(date +%M) % 10)) -eq 0 ]; then
        STATUS=$(curl -s "$BACKEND_URL/api/trading/status" 2>/dev/null)
        log "상태 체크: $STATUS"
    fi

    sleep 60
done

# 매매 중지
log "매매 중지..."
curl -s -X POST "$BACKEND_URL/api/trading/stop" >> "$LOG_FILE" 2>&1

log "=========================================="
log "자동매매 종료 완료"
log "=========================================="
