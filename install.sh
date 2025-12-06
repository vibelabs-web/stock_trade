#!/bin/bash

# 한국투자증권 자동매매 시스템 설치 스크립트

echo "======================================"
echo "한국투자증권 자동매매 시스템 설치"
echo "======================================"
echo ""

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

cd "$(dirname "$0")"

# ===== 백엔드 설치 =====
echo -e "${BLUE}1️⃣  백엔드 설치 중...${NC}"
echo ""

if [ ! -d "venv" ]; then
    echo -e "${YELLOW}⚙️  Python 가상환경 생성 중...${NC}"
    python3 -m venv venv
fi

source venv/bin/activate

if [ -f "backend/requirements.txt" ]; then
    echo -e "${YELLOW}📦 Python 패키지 설치 중...${NC}"
    pip install --upgrade pip -q
    pip install -r backend/requirements.txt
    
    echo -e "${GREEN}✅ 백엔드 설치 완료!${NC}"
    echo ""
else
    echo -e "${RED}❌ backend/requirements.txt 파일을 찾을 수 없습니다.${NC}"
    exit 1
fi

# ===== 프론트엔드 설치 =====
echo -e "${BLUE}2️⃣  프론트엔드 설치 중...${NC}"
echo ""

# Node.js 확인
if ! command -v node &> /dev/null; then
    echo -e "${RED}❌ Node.js가 설치되어 있지 않습니다.${NC}"
    echo ""
    echo -e "${YELLOW}Node.js 설치 방법:${NC}"
    echo ""
    echo "방법 1: Homebrew 사용 (권장)"
    echo "  brew install node"
    echo ""
    echo "방법 2: 공식 웹사이트에서 다운로드"
    echo "  https://nodejs.org/"
    echo ""
    echo "방법 3: nvm 사용"
    echo "  curl -o- https://raw.githubusercontent.com/nvm-sh/nvm/v0.39.0/install.sh | bash"
    echo "  nvm install 20"
    echo ""
    echo -e "${YELLOW}Node.js 설치 후 이 스크립트를 다시 실행하세요.${NC}"
    exit 1
fi

NODE_VERSION=$(node --version)
NPM_VERSION=$(npm --version)

echo -e "${GREEN}✅ Node.js 버전: ${NODE_VERSION}${NC}"
echo -e "${GREEN}✅ npm 버전: ${NPM_VERSION}${NC}"
echo ""

if [ ! -d "frontend" ]; then
    echo -e "${RED}❌ frontend 디렉토리를 찾을 수 없습니다.${NC}"
    exit 1
fi

cd frontend

# package.json 확인
if [ ! -f "package.json" ]; then
    echo -e "${RED}❌ package.json 파일을 찾을 수 없습니다.${NC}"
    exit 1
fi

echo -e "${YELLOW}📦 npm 패키지 설치 중... (시간이 걸릴 수 있습니다)${NC}"
npm install --legacy-peer-deps

if [ $? -eq 0 ]; then
    echo -e "${GREEN}✅ 프론트엔드 설치 완료!${NC}"
    echo ""
    
    # 환경변수 파일 생성
    if [ ! -f ".env.local" ]; then
        echo -e "${YELLOW}⚙️  환경변수 파일 생성 중...${NC}"
        if [ -f ".env.local.example" ]; then
            cp .env.local.example .env.local
            echo -e "${GREEN}✅ .env.local 파일이 생성되었습니다.${NC}"
        fi
    fi
else
    echo -e "${RED}❌ 프론트엔드 설치 실패${NC}"
    exit 1
fi

cd ..

echo ""
echo "======================================"
echo -e "${GREEN}🎉 설치가 완료되었습니다!${NC}"
echo "======================================"
echo ""
echo "다음 명령어로 서버를 시작하세요:"
echo ""
echo -e "${BLUE}  ./start.sh${NC}"
echo ""
echo "또는 수동으로:"
echo ""
echo "백엔드:"
echo -e "  ${BLUE}cd backend && source ../venv/bin/activate && python main.py${NC}"
echo ""
echo "프론트엔드:"
echo -e "  ${BLUE}cd frontend && npm run dev${NC}"
echo ""

