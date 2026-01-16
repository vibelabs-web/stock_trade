import requests
import json
import toml
import os
from datetime import datetime, timedelta

# Secrets 로드 (streamlit 대신 직접 로드)
def load_secrets():
    """secrets.toml 파일에서 API 키를 로드합니다."""
    # Docker 환경변수 SECRETS_DIR 우선 사용
    secrets_dir = os.environ.get('SECRETS_DIR')
    if secrets_dir:
        secrets_path = os.path.join(secrets_dir, '.streamlit', 'secrets.toml')
    else:
        secrets_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), '.streamlit', 'secrets.toml')

    try:
        return toml.load(secrets_path)
    except Exception as e:
        print(f"Error loading secrets from {secrets_path}: {e}")
        return {}

SECRETS = load_secrets()

# KIS API Base URL (secrets.toml에서 읽거나 기본값 사용)
# 모의투자: https://openapivts.koreainvestment.com:29443
# 실투자:   https://openapi.koreainvestment.com:9443
URL_BASE = SECRETS.get("URL_BASE", "https://openapivts.koreainvestment.com:29443")

def get_base_headers():
    """Returns basic headers for requests."""
    return {
        "Content-Type": "application/json; charset=utf-8",
        "tr_id": "",  # Will be set per API call
        "custtype": "P"
    }

def auth():
    """
    Authenticates with KIS API and returns the access token.
    Uses credentials from st.secrets.
    토큰을 session_state에 캐싱하여 1분당 1회 제한을 피합니다.
    """
    # 메모리 캐시 (간단한 구현, 실제로는 Redis 등 사용 권장)
    if hasattr(auth, '_cached_token') and hasattr(auth, '_token_expires'):
        if datetime.now() < auth._token_expires:
            return auth._cached_token
    
    # 새 토큰 발급
    APP_KEY = SECRETS.get("APP_KEY")
    APP_SECRET = SECRETS.get("APP_SECRET")
    
    if not APP_KEY or not APP_SECRET:
        print("Error: API 키가 설정되지 않았습니다.")
        return None
    
    headers = {"content-type": "application/json"}
    body = {
        "grant_type": "client_credentials",
        "appkey": APP_KEY,
        "appsecret": APP_SECRET
    }
    
    PATH = "oauth2/tokenP"
    URL = f"{URL_BASE}/{PATH}"
    
    try:
        res = requests.post(URL, headers=headers, data=json.dumps(body))
        
        if res.status_code == 200:
            data = res.json()
            token = data.get("access_token")
            
            if token:
                # 토큰을 메모리에 캐시
                # 한국투자증권 API 토큰은 보통 24시간 유효하지만, 안전하게 23시간으로 설정
                expires_at = datetime.now() + timedelta(hours=23)
                auth._cached_token = token
                auth._token_expires = expires_at
                return token
            else:
                print("Authentication Failed: Token not found in response")
                return None
        else:
            error_text = res.text
            # 1분당 1회 제한 오류인 경우 특별 처리
            if "EGW00133" in error_text or "1분당 1회" in error_text:
                # 기존 토큰이 있으면 그것을 사용
                if hasattr(auth, '_cached_token'):
                    print("Warning: 토큰 발급 제한, 기존 토큰 재사용")
                    return auth._cached_token
                else:
                    print("Error: 토큰 발급 제한, 1분 후 다시 시도")
                    return None
            else:
                print(f"Authentication Failed: {error_text}")
                return None
    except Exception as e:
        print(f"Authentication Error: {str(e)}")
        # 기존 토큰이 있으면 그것을 사용
        if hasattr(auth, '_cached_token'):
            return auth._cached_token
        return None

def get_auth_headers(token):
    """
    Returns headers required for authenticated API calls.
    """
    APP_KEY = SECRETS.get("APP_KEY")
    APP_SECRET = SECRETS.get("APP_SECRET")
    
    return {
        "Content-Type": "application/json",
        "authorization": f"Bearer {token}",
        "appKey": APP_KEY,
        "appSecret": APP_SECRET
    }
