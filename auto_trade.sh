#!/bin/bash

# ============================================
# 한국투자증권 자동매매 시스템 - 자동 실행 스크립트
# 크론탭/launchd에서 오전 8:55에 실행
# ============================================

# 설정
PROJECT_DIR="/Volumes/Database/Project/stock_trade"
LOG_DIR="$PROJECT_DIR/logs"
LOG_FILE="$LOG_DIR/auto_trade_$(date +%Y%m%d).log"
BACKEND_URL="http://localhost:8100"

# 색상 (로그용)
log() {
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] $1" | tee -a "$LOG_FILE"
}

# 로그 디렉토리 생성
mkdir -p "$LOG_DIR"

log "=========================================="
log "자동매매 시스템 시작"
log "=========================================="

# 주말 체크 (토요일=6, 일요일=0)
DAY_OF_WEEK=$(date +%u)
if [ "$DAY_OF_WEEK" -eq 6 ] || [ "$DAY_OF_WEEK" -eq 7 ]; then
    log "주말입니다. 매매를 실행하지 않습니다."
    exit 0
fi

# 공휴일 체크 (선택적 - 수동으로 holidays.txt에 추가)
HOLIDAYS_FILE="$PROJECT_DIR/holidays.txt"
TODAY=$(date +%Y-%m-%d)
if [ -f "$HOLIDAYS_FILE" ] && grep -q "$TODAY" "$HOLIDAYS_FILE"; then
    log "공휴일입니다 ($TODAY). 매매를 실행하지 않습니다."
    exit 0
fi

# 프로젝트 디렉토리로 이동
cd "$PROJECT_DIR"

# 기존 서버 종료 (있으면)
log "기존 서버 확인 및 종료..."
./stop.sh >> "$LOG_FILE" 2>&1

sleep 2

# 1. 백엔드 서버 시작
log "백엔드 서버 시작 중..."

source venv/bin/activate
cd backend
python main.py >> "$LOG_DIR/backend_$(date +%Y%m%d).log" 2>&1 &
BACKEND_PID=$!
echo $BACKEND_PID > "$PROJECT_DIR/.backend.pid"
cd "$PROJECT_DIR"

log "백엔드 PID: $BACKEND_PID"

# 2. 서버 준비 대기 (최대 30초)
log "서버 준비 대기 중..."
for i in {1..30}; do
    if curl -s "$BACKEND_URL/api/health" > /dev/null 2>&1; then
        log "서버 준비 완료!"
        break
    fi
    sleep 1
done

# 서버 상태 확인
if ! curl -s "$BACKEND_URL/api/health" > /dev/null 2>&1; then
    log "ERROR: 서버 시작 실패!"
    exit 1
fi

# 3. 토큰 발급
log "인증 토큰 발급 중..."
TOKEN_RESPONSE=$(curl -s -X POST "$BACKEND_URL/api/auth/token")
log "토큰 응답: $TOKEN_RESPONSE"

# 4. 장 시작 시간까지 대기 (09:00)
# 현재 시간이 09:00 이전이면 대기
CURRENT_HOUR=$(date +%H)
CURRENT_MIN=$(date +%M)

if [ "$CURRENT_HOUR" -lt 9 ]; then
    WAIT_UNTIL="09:00"
    log "장 시작 시간(09:00)까지 대기..."

    while [ "$(date +%H%M)" -lt "0900" ]; do
        sleep 30
    done
    log "09:00 도달!"
fi

# 5. 매매 시작 API 호출
log "매매 시작 API 호출..."
START_RESPONSE=$(curl -s -X POST "$BACKEND_URL/api/trading/start")
log "매매 시작 응답: $START_RESPONSE"

# 6. 상태 체크
sleep 5
STATUS_RESPONSE=$(curl -s "$BACKEND_URL/api/trading/status")
log "매매 상태: $STATUS_RESPONSE"

log "=========================================="
log "자동매매가 시작되었습니다!"
log "장 마감(15:30) 후 자동 종료됩니다."
log "=========================================="

# 7. 장 마감까지 모니터링 (15:30까지)
while true; do
    CURRENT_TIME=$(date +%H%M)

    # 15:30 이후면 종료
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

# 8. 매매 중지 및 서버 종료
log "매매 중지 중..."
curl -s -X POST "$BACKEND_URL/api/trading/stop" >> "$LOG_FILE" 2>&1

sleep 5

log "서버 종료 중..."
./stop.sh >> "$LOG_FILE" 2>&1

log "=========================================="
log "자동매매 종료 완료"
log "=========================================="
