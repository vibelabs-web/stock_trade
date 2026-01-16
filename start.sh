#!/bin/bash

# 한국투자증권 자동매매 시스템 V2.0 시작 스크립트

echo "======================================"
echo "한국투자증권 자동매매 시스템 V2.0"
echo "======================================"
echo ""

# 터미널 색상
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# 프로젝트 루트 디렉토리로 이동
cd "$(dirname "$0")"

echo "1️⃣  백엔드 서버 시작 중..."
echo ""

# 백엔드 디렉토리 확인
if [ ! -d "backend" ]; then
    echo -e "${RED}❌ backend 디렉토리를 찾을 수 없습니다.${NC}"
    exit 1
fi

# 백엔드 가상환경 확인 및 생성
if [ ! -d "venv" ]; then
    echo -e "${YELLOW}⚙️  가상환경을 생성합니다...${NC}"
    python3 -m venv venv
fi

# 가상환경 활성화 및 의존성 설치
source venv/bin/activate
pip install -q -r backend/requirements.txt

# 백엔드 서버 시작 (백그라운드)
echo -e "${GREEN}✅ 백엔드 서버를 시작합니다 (포트 8100)${NC}"
cd backend
python main.py > ../backend.log 2>&1 &
BACKEND_PID=$!
cd ..

sleep 2

echo ""
echo "2️⃣  프론트엔드 서버 시작 중..."
echo ""

# 프론트엔드 디렉토리 확인
if [ ! -d "frontend" ]; then
    echo -e "${RED}❌ frontend 디렉토리를 찾을 수 없습니다.${NC}"
    kill $BACKEND_PID
    exit 1
fi

cd frontend

# node_modules 확인
if [ ! -d "node_modules" ]; then
    echo -e "${YELLOW}⚙️  npm 패키지를 설치합니다...${NC}"
    npm install
fi

# 환경변수 파일 확인
if [ ! -f ".env.local" ]; then
    echo -e "${YELLOW}⚠️  .env.local 파일이 없습니다. 예제 파일에서 복사합니다...${NC}"
    cp .env.local.example .env.local
fi

echo -e "${GREEN}✅ 프론트엔드 서버를 시작합니다 (포트 3100)${NC}"
npm run dev > ../frontend.log 2>&1 &
FRONTEND_PID=$!

cd ..

echo ""
echo "======================================"
echo -e "${GREEN}🚀 서버가 시작되었습니다!${NC}"
echo "======================================"
echo ""
echo "📡 백엔드 API:    http://localhost:8100"
echo "📄 API 문서:      http://localhost:8100/docs"
echo "🌐 프론트엔드:    http://localhost:3100"
echo ""
echo "PID: Backend=$BACKEND_PID, Frontend=$FRONTEND_PID"
echo ""
echo "중지하려면 Ctrl+C를 누르세요"
echo ""

# PID 파일 저장
echo $BACKEND_PID > .backend.pid
echo $FRONTEND_PID > .frontend.pid

# 로그 모니터링
trap 'echo ""; echo "서버를 종료합니다..."; kill $BACKEND_PID $FRONTEND_PID; rm -f .backend.pid .frontend.pid; exit' INT

# 서버 계속 실행
wait

