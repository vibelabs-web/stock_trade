#!/bin/bash

# ============================================
# 매매 시작 스크립트 (Docker 상시 실행 환경)
# 오전 9:00에 launchd로 실행
# ============================================

PROJECT_DIR="/Volumes/Database/Project/stock_trade"
LOG_FILE="$PROJECT_DIR/logs/trading_$(date +%Y%m%d).log"
BACKEND_URL="http://localhost:8100"

log() {
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] $1" | tee -a "$LOG_FILE"
}

mkdir -p "$PROJECT_DIR/logs"

# 주말 체크
DAY_OF_WEEK=$(date +%u)
if [ "$DAY_OF_WEEK" -eq 6 ] || [ "$DAY_OF_WEEK" -eq 7 ]; then
    log "주말 - 매매 안함"
    exit 0
fi

# 공휴일 체크
if [ -f "$PROJECT_DIR/holidays.txt" ] && grep -q "$(date +%Y-%m-%d)" "$PROJECT_DIR/holidays.txt"; then
    log "공휴일 - 매매 안함"
    exit 0
fi

log "=========================================="
log "매매 시작"
log "=========================================="

# 서버 상태 확인
if ! curl -s "$BACKEND_URL/api/health" > /dev/null 2>&1; then
    log "ERROR: 백엔드 서버 연결 실패"
    exit 1
fi

# 토큰 발급
curl -s -X POST "$BACKEND_URL/api/auth/token" > /dev/null

# 매매 시작
RESPONSE=$(curl -s -X POST "$BACKEND_URL/api/trading/start")
log "매매 시작: $RESPONSE"

log "=========================================="
