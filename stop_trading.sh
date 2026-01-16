#!/bin/bash

# ============================================
# 매매 중지 스크립트 (Docker 상시 실행 환경)
# 오후 15:30에 launchd로 실행
# ============================================

PROJECT_DIR="/Volumes/Database/Project/stock_trade"
LOG_FILE="$PROJECT_DIR/logs/trading_$(date +%Y%m%d).log"
BACKEND_URL="http://localhost:8100"

log() {
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] $1" | tee -a "$LOG_FILE"
}

log "=========================================="
log "매매 중지"
log "=========================================="

# 매매 중지
RESPONSE=$(curl -s -X POST "$BACKEND_URL/api/trading/stop")
log "매매 중지: $RESPONSE"

log "=========================================="
