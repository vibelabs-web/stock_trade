#!/bin/bash

# ============================================
# 자동매매 스케줄러 설치 스크립트
# macOS launchd에 자동 실행 등록
# ============================================

PROJECT_DIR="/Volumes/Database/Project/stock_trade"
PLIST_NAME="com.stock.autotrade.plist"
PLIST_SRC="$PROJECT_DIR/$PLIST_NAME"
PLIST_DST="$HOME/Library/LaunchAgents/$PLIST_NAME"

echo "=========================================="
echo "자동매매 스케줄러 설치"
echo "=========================================="
echo ""

# 1. 로그 디렉토리 생성
echo "1. 로그 디렉토리 생성..."
mkdir -p "$PROJECT_DIR/logs"

# 2. 스크립트 실행 권한 부여
echo "2. 스크립트 실행 권한 부여..."
chmod +x "$PROJECT_DIR/auto_trade.sh"
chmod +x "$PROJECT_DIR/start.sh"
chmod +x "$PROJECT_DIR/stop.sh"

# 3. 기존 launchd 작업 제거 (있으면)
echo "3. 기존 스케줄 제거..."
launchctl unload "$PLIST_DST" 2>/dev/null

# 4. LaunchAgents 디렉토리 확인
echo "4. LaunchAgents 디렉토리 확인..."
mkdir -p "$HOME/Library/LaunchAgents"

# 5. plist 파일 복사
echo "5. plist 파일 설치..."
cp "$PLIST_SRC" "$PLIST_DST"

# 6. launchd에 등록
echo "6. 스케줄러 등록..."
launchctl load "$PLIST_DST"

# 7. 상태 확인
echo ""
echo "=========================================="
echo "설치 완료!"
echo "=========================================="
echo ""
echo "스케줄 정보:"
echo "  - 실행 시간: 매일 오전 8:55 (한국 시간)"
echo "  - 종료 시간: 오후 3:30 (자동)"
echo ""
echo "명령어:"
echo "  - 상태 확인: launchctl list | grep stock"
echo "  - 수동 실행: $PROJECT_DIR/auto_trade.sh"
echo "  - 스케줄 제거: launchctl unload $PLIST_DST"
echo ""
echo "로그 위치: $PROJECT_DIR/logs/"
echo ""

# 상태 출력
echo "현재 상태:"
launchctl list | grep stock || echo "  (아직 실행 대기 중)"
