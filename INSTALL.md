# 설치 가이드

## 필수 요구사항

- Python 3.10 이상
- Node.js 18 이상 (npm 포함)
- macOS / Linux / Windows (WSL)

## 자동 설치 (권장)

```bash
./install.sh
```

## 수동 설치

### 1. Node.js 설치 (필요한 경우)

#### macOS (Homebrew)
```bash
brew install node
```

#### Linux (Ubuntu/Debian)
```bash
curl -fsSL https://deb.nodesource.com/setup_20.x | sudo -E bash -
sudo apt-get install -y nodejs
```

#### Windows
- https://nodejs.org/ 에서 설치 프로그램 다운로드

### 2. 백엔드 설치

```bash
# 가상환경 생성
python3 -m venv venv

# 가상환경 활성화
source venv/bin/activate  # macOS/Linux
# 또는
venv\Scripts\activate  # Windows

# 의존성 설치
pip install -r backend/requirements.txt
```

### 3. 프론트엔드 설치

```bash
cd frontend

# npm 패키지 설치
npm install

# 환경변수 파일 생성
cp .env.local.example .env.local
```

## 설치 확인

### 백엔드 확인
```bash
source venv/bin/activate
python -c "import fastapi; print('FastAPI 설치 완료')"
```

### 프론트엔드 확인
```bash
cd frontend
npm list next
```

## 문제 해결

### Node.js가 설치되지 않는 경우
- Homebrew가 설치되어 있는지 확인: `brew --version`
- 공식 웹사이트에서 직접 다운로드: https://nodejs.org/

### Python 가상환경 오류
- Python 버전 확인: `python3 --version` (3.10 이상 필요)
- venv 모듈 확인: `python3 -m venv --help`

### npm 설치 실패
- 네트워크 연결 확인
- npm 캐시 클리어: `npm cache clean --force`
- 권한 문제: `sudo npm install` (권장하지 않음)

