#!/bin/bash

# 서버 중지 스크립트

echo "서버를 중지합니다..."

# PID 파일에서 프로세스 ID 읽기
if [ -f ".backend.pid" ]; then
    BACKEND_PID=$(cat .backend.pid)
    kill $BACKEND_PID 2>/dev/null && echo "✅ 백엔드 서버 중지 (PID: $BACKEND_PID)"
    rm -f .backend.pid
fi

if [ -f ".frontend.pid" ]; then
    FRONTEND_PID=$(cat .frontend.pid)
    kill $FRONTEND_PID 2>/dev/null && echo "✅ 프론트엔드 서버 중지 (PID: $FRONTEND_PID)"
    rm -f .frontend.pid
fi

# 포트로 강제 종료 (백업)
lsof -ti:8100 | xargs kill -9 2>/dev/null
lsof -ti:3100 | xargs kill -9 2>/dev/null

echo "✅ 모든 서버가 중지되었습니다."

