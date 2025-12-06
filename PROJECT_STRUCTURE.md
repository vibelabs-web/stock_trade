# 프로젝트 구조

## 최종 디렉토리 구조

```
stock_trade/
├── 📁 backend/                    # 백엔드 (Python FastAPI)
│   ├── main.py                   # API 서버 메인
│   ├── kis_auth.py               # 한투 API 인증
│   ├── kis_api.py                # 한투 API 클라이언트
│   ├── logic.py                  # 매매 로직
│   ├── strategy.py               # 전략 계산
│   ├── stock_info.py             # 종목 검색
│   ├── config_manager.py         # 설정 관리
│   ├── requirements.txt          # Python 의존성
│   └── __init__.py
│
├── 📁 frontend/                   # 프론트엔드 (Next.js 16)
│   ├── app/
│   │   ├── layout.tsx            # 루트 레이아웃
│   │   ├── page.tsx              # 메인 대시보드
│   │   └── globals.css           # 글로벌 스타일
│   ├── components/
│   │   ├── ui/                   # ShadCN UI 컴포넌트
│   │   │   ├── button.tsx
│   │   │   ├── card.tsx
│   │   │   ├── dialog.tsx
│   │   │   ├── input.tsx
│   │   │   └── label.tsx
│   │   └── settings-modal.tsx    # 설정 모달 (종목 검색 포함)
│   ├── lib/
│   │   ├── api.ts                # 백엔드 API 클라이언트
│   │   └── utils.ts              # 유틸리티 함수
│   ├── package.json
│   ├── tsconfig.json
│   ├── tailwind.config.ts
│   ├── next.config.ts
│   ├── postcss.config.mjs
│   └── .env.local                # 환경변수
│
├── 📁 .streamlit/                 # API 키 저장소
│   └── secrets.toml              # 한투 API 키
│
├── 📄 README.md                   # 메인 문서
├── 📄 INSTALL.md                  # 설치 가이드
├── 📄 .gitignore                  # Git 무시 파일
├── 📄 .cursorignore              # Cursor 무시 파일
│
├── 🚀 start.sh                    # 서버 시작 스크립트
├── ⏹️  stop.sh                     # 서버 중지 스크립트
├── 📦 install.sh                  # 설치 스크립트
│
├── 📊 user_config.toml            # 사용자 설정 (자동 생성)
├── 📊 user_config.example.toml   # 설정 예제
├── 📊 trade_log.csv               # 매매 기록 (자동 생성)
│
└── 📁 venv/                       # Python 가상환경
```

## 파일 역할

### 백엔드 (backend/)
- **main.py**: FastAPI 서버, RESTful API 엔드포인트 정의
- **kis_auth.py**: 한국투자증권 API 인증 및 토큰 관리
- **kis_api.py**: 한투 API 호출 함수들 (현재가, 일봉, 분봉 등)
- **logic.py**: 매매 로직 (14분 변동폭, ATR 계산 등)
- **strategy.py**: 전략 계산 함수
- **stock_info.py**: 종목 검색 (KRX API 활용)
- **config_manager.py**: 설정 파일 저장/로드

### 프론트엔드 (frontend/)
- **app/page.tsx**: 메인 대시보드 페이지
- **components/settings-modal.tsx**: 설정 모달 (종목 검색 + 매매 설정)
- **lib/api.ts**: 백엔드 API 호출 클라이언트
- **components/ui/**: ShadCN UI 컴포넌트들

### 설정 파일
- **user_config.toml**: 사용자 설정 (종목, 투자금, K값 등)
- **.streamlit/secrets.toml**: 한투 API 키 (수동 생성 필요)
- **frontend/.env.local**: 프론트엔드 환경변수

### 실행 스크립트
- **start.sh**: 백엔드 + 프론트엔드 동시 시작
- **stop.sh**: 서버 중지
- **install.sh**: 의존성 설치

## 데이터 흐름

```
Frontend (Next.js)
    ↓ HTTP Request
Backend API (FastAPI)
    ↓ Call
Python Modules (kis_api, logic, etc.)
    ↓ API Call
한국투자증권 API
```

## 설정 흐름

1. 사용자가 프론트엔드 설정 모달에서 종목 검색
2. 백엔드 API로 검색 요청
3. 종목 선택 + 매매 설정 입력
4. 저장 버튼 클릭
5. 백엔드가 `user_config.toml`에 저장
6. 다음 실행 시 자동 로드

