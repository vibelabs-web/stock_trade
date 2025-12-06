# 한국투자증권 자동매매 시스템 V2.0

**완전히 새로운 아키텍처**: 백엔드(FastAPI) + 프론트엔드(Next.js + ShadCN) 분리

## 🏗️ 아키텍처

```
├── backend/              # Python FastAPI 백엔드
│   ├── main.py          # API 서버 메인
│   └── requirements.txt # Python 의존성
│
├── frontend/            # Next.js 16 프론트엔드
│   ├── app/            # Next.js App Router
│   ├── components/     # React 컴포넌트 (ShadCN)
│   └── lib/            # API 클라이언트 & Utils
│
└── (기존 파일들)        # 기존 Streamlit 파일들
```

## 🚀 빠른 시작

### 1. 백엔드 실행

```bash
cd backend

# 가상환경 생성 (선택사항)
python3 -m venv venv
source venv/bin/activate

# 의존성 설치
pip install -r requirements.txt

# 서버 실행
python main.py
# 또는
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

백엔드 API: `http://localhost:8000`  
API 문서: `http://localhost:8000/docs`

### 2. 프론트엔드 실행

```bash
cd frontend

# 의존성 설치
npm install
# 또는
yarn install
# 또는
pnpm install

# 환경변수 설정
cp .env.local.example .env.local

# 개발 서버 실행
npm run dev
```

프론트엔드: `http://localhost:3000`

## 📋 주요 기능

### 백엔드 API (FastAPI)

- **인증**: `/api/auth/token` - 한국투자증권 API 토큰 발급
- **종목 검색**: `/api/stocks/search` - 종목명/코드로 검색
- **종목 정보**: `/api/stocks/{code}/info` - 상세 정보 조회
- **설정 관리**: `/api/config` - 설정 조회/저장/초기화
- **매매 제어**: `/api/trading/start`, `/api/trading/stop`
- **매매 기록**: `/api/trading/logs` - 거래 내역 조회

### 프론트엔드 (Next.js + ShadCN)

- ✅ **현대적인 UI**: ShadCN 기반 아름다운 컴포넌트
- ✅ **설정 모달**: 독립적인 설정 관리 모달 폼
- ✅ **실시간 업데이트**: SWR로 자동 데이터 갱신
- ✅ **반응형 디자인**: 모바일/태블릿/데스크톱 지원
- ✅ **타입 안전성**: TypeScript 완벽 지원

## 🎨 기술 스택

### 백엔드
- Python 3.10+
- FastAPI 0.104+
- Uvicorn (ASGI 서버)
- Pandas, NumPy

### 프론트엔드
- Next.js 16.0.7 (App Router)
- React 19
- TypeScript
- ShadCN UI (Radix UI + Tailwind)
- Axios + SWR (데이터 페칭)
- Lucide Icons

## 📁 프로젝트 구조 상세

```
backend/
├── main.py                 # FastAPI 애플리케이션
└── requirements.txt        # Python 의존성

frontend/
├── app/
│   ├── layout.tsx         # 루트 레이아웃
│   ├── page.tsx           # 메인 페이지
│   └── globals.css        # 글로벌 스타일
├── components/
│   ├── ui/                # ShadCN UI 컴포넌트
│   │   ├── button.tsx
│   │   ├── card.tsx
│   │   ├── dialog.tsx
│   │   ├── input.tsx
│   │   └── label.tsx
│   └── settings-modal.tsx # 설정 모달
├── lib/
│   ├── api.ts             # 백엔드 API 클라이언트
│   └── utils.ts           # 유틸리티 함수
├── package.json
├── tsconfig.json
├── tailwind.config.ts
└── next.config.ts
```

## 🔧 개발 가이드

### API 엔드포인트 추가

1. `backend/main.py`에 새 엔드포인트 추가
2. `frontend/lib/api.ts`에 API 함수 추가
3. 프론트엔드 컴포넌트에서 사용

### 새 페이지 추가

1. `frontend/app/[페이지명]/page.tsx` 생성
2. Next.js 자동 라우팅

### UI 컴포넌트 추가

1. ShadCN CLI 사용:
   ```bash
   npx shadcn@latest add [component-name]
   ```

## 🌐 환경 변수

### 백엔드
- API 키는 `.streamlit/secrets.toml` 사용 (기존 호환)

### 프론트엔드
```env
# .env.local
NEXT_PUBLIC_API_URL=http://localhost:8000
```

## 🐛 트러블슈팅

### CORS 오류
- 백엔드 `main.py`의 CORS 설정 확인
- 프론트엔드 URL이 `allow_origins`에 포함되어 있는지 확인

### 포트 충돌
- 백엔드: 8000번 포트 사용
- 프론트엔드: 3000번 포트 사용
- 충돌 시 포트 변경

## 📝 TODO

- [ ] WebSocket으로 실시간 가격 업데이트
- [ ] 차트 라이브러리 통합
- [ ] 백테스팅 기능
- [ ] 알림 시스템
- [ ] 다크 모드 토글

## 📄 라이선스

MIT License

## 🙋‍♂️ 기여

이슈 및 PR 환영합니다!

