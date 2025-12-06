import pandas as pd
import requests
import io
from datetime import datetime
from functools import lru_cache

# FinanceDataReader 대체: 한국투자증권 API 사용
try:
    import FinanceDataReader as fdr
    FDR_AVAILABLE = True
except ImportError:
    FDR_AVAILABLE = False

@lru_cache(maxsize=1)
def fetch_krx_stock_list():
    """
    KRX 공개 API를 사용하여 전체 종목 리스트를 가져옵니다.
    실패 시 기본 종목 리스트를 반환합니다.
    """
    stocks = []
    
    try:
        # KRX 종목 마스터 데이터 다운로드
        url = "http://data.krx.co.kr/comm/bldAttendant/getJsonData.cmd"
        
        # KOSPI 종목
        params_kospi = {
            "bld": "dbms/MDC/STAT/standard/MDCSTAT01501",
            "locale": "ko_KR",
            "isurCd": "1"  # 1: KOSPI
        }
        
        # KOSDAQ 종목
        params_kosdaq = {
            "bld": "dbms/MDC/STAT/standard/MDCSTAT01501",
            "locale": "ko_KR",
            "isurCd": "2"  # 2: KOSDAQ
        }
        
        # KOSPI 조회
        try:
            res_kospi = requests.get(url, params=params_kospi, timeout=10)
            if res_kospi.status_code == 200:
                data_kospi = res_kospi.json()
                if 'OutBlock_1' in data_kospi and isinstance(data_kospi['OutBlock_1'], list):
                    for item in data_kospi['OutBlock_1']:
                        code = str(item.get('ISU_SRT_CD', '')).strip()
                        name = str(item.get('ISU_ABBRV', '')).strip()
                        if code and name and len(code) == 6:
                            stocks.append({
                                'Code': code,
                                'Name': name,
                                'Market': 'KOSPI'
                            })
        except Exception as e:
            # 조용히 실패 처리 (기본 리스트 사용)
            pass
        
        # KOSDAQ 조회
        try:
            res_kosdaq = requests.get(url, params=params_kosdaq, timeout=10)
            if res_kosdaq.status_code == 200:
                data_kosdaq = res_kosdaq.json()
                if 'OutBlock_1' in data_kosdaq and isinstance(data_kosdaq['OutBlock_1'], list):
                    for item in data_kosdaq['OutBlock_1']:
                        code = str(item.get('ISU_SRT_CD', '')).strip()
                        name = str(item.get('ISU_ABBRV', '')).strip()
                        if code and name and len(code) == 6:
                            stocks.append({
                                'Code': code,
                                'Name': name,
                                'Market': 'KOSDAQ'
                            })
        except Exception as e:
            # 조용히 실패 처리 (기본 리스트 사용)
            pass
        
        if stocks and len(stocks) > 50:  # 충분한 종목이 조회된 경우만 사용
            df = pd.DataFrame(stocks)
            df = df.drop_duplicates(subset=['Code'])  # 중복 제거
            return df
        else:
            # KRX API 실패 시 기본 리스트 사용
            return get_default_stocks()
            
    except Exception as e:
        # 전체 실패 시 기본 리스트 반환
        return get_default_stocks()

@lru_cache(maxsize=1)
def get_stock_dict():
    """
    Fetches KRX stock listing and returns a dictionary: {Name: Code}.
    Cached by Streamlit to avoid redundant API calls.
    """
    if FDR_AVAILABLE:
        try:
            df = fdr.StockListing('KRX')
            stock_dict = dict(zip(df['Name'], df['Code']))
            return stock_dict
        except Exception as e:
            print(f"Error fetching stock list with FDR: {e}")
    
    # KRX API 사용
    df = fetch_krx_stock_list()
    if not df.empty:
        stock_dict = dict(zip(df['Name'], df['Code']))
        return stock_dict
    
    return {}

@lru_cache(maxsize=1)
def get_stock_dataframe():
    """
    Fetches KRX stock listing and returns a DataFrame.
    Cached by Streamlit to avoid redundant API calls.
    """
    if FDR_AVAILABLE:
        try:
            df = fdr.StockListing('KRX')
            return df[['Code', 'Name', 'Market']].copy()
        except Exception as e:
            print(f"Error fetching stock list with FDR: {e}")
    
    # KRX API 사용
    return fetch_krx_stock_list()

def get_default_stocks():
    """
    기본 종목 리스트 (KRX API 실패 시 사용)
    주요 상장 종목 확장 버전
    """
    default_stocks = [
        # 대형주 (KOSPI)
        {'Code': '005930', 'Name': '삼성전자', 'Market': 'KOSPI'},
        {'Code': '000660', 'Name': 'SK하이닉스', 'Market': 'KOSPI'},
        {'Code': '035720', 'Name': '카카오', 'Market': 'KOSPI'},
        {'Code': '005380', 'Name': '현대차', 'Market': 'KOSPI'},
        {'Code': '051910', 'Name': 'LG화학', 'Market': 'KOSPI'},
        {'Code': '006400', 'Name': '삼성SDI', 'Market': 'KOSPI'},
        {'Code': '028260', 'Name': '삼성물산', 'Market': 'KOSPI'},
        {'Code': '105560', 'Name': 'KB금융', 'Market': 'KOSPI'},
        {'Code': '055550', 'Name': '신한지주', 'Market': 'KOSPI'},
        {'Code': '003670', 'Name': '포스코홀딩스', 'Market': 'KOSPI'},
        {'Code': '096770', 'Name': 'SK이노베이션', 'Market': 'KOSPI'},
        {'Code': '032830', 'Name': '삼성생명', 'Market': 'KOSPI'},
        {'Code': '207940', 'Name': '삼성바이오로직스', 'Market': 'KOSPI'},
        {'Code': '006260', 'Name': 'LS', 'Market': 'KOSPI'},
        {'Code': '012330', 'Name': '현대모비스', 'Market': 'KOSPI'},
        {'Code': '066570', 'Name': 'LG전자', 'Market': 'KOSPI'},
        {'Code': '034730', 'Name': 'SK', 'Market': 'KOSPI'},
        {'Code': '003550', 'Name': 'LG', 'Market': 'KOSPI'},
        {'Code': '017670', 'Name': 'SK텔레콤', 'Market': 'KOSPI'},
        {'Code': '009150', 'Name': '삼성전기', 'Market': 'KOSPI'},
        {'Code': '000270', 'Name': '기아', 'Market': 'KOSPI'},
        {'Code': '018260', 'Name': '삼성에스디에스', 'Market': 'KOSPI'},
        {'Code': '323410', 'Name': '카카오뱅크', 'Market': 'KOSPI'},
        {'Code': '329180', 'Name': 'HD현대중공업', 'Market': 'KOSPI'},
        {'Code': '259960', 'Name': '크래프톤', 'Market': 'KOSPI'},
        
        # 삼성 계열
        {'Code': '010140', 'Name': '삼성중공업', 'Market': 'KOSPI'},
        {'Code': '000810', 'Name': '삼성화재', 'Market': 'KOSPI'},
        {'Code': '009150', 'Name': '삼성전기', 'Market': 'KOSPI'},
        {'Code': '016360', 'Name': '삼성증권', 'Market': 'KOSPI'},
        {'Code': '028050', 'Name': '삼성엔지니어링', 'Market': 'KOSPI'},
        
        # 현대 계열
        {'Code': '009540', 'Name': '현대중공업', 'Market': 'KOSPI'},
        {'Code': '011200', 'Name': '현대상선', 'Market': 'KOSPI'},
        {'Code': '267250', 'Name': '현대중공업지주', 'Market': 'KOSPI'},
        
        # 조선
        {'Code': '042660', 'Name': '대우조선해양', 'Market': 'KOSPI'},
        {'Code': '042660', 'Name': '한화오션', 'Market': 'KOSPI'},
        
        # 금융
        {'Code': '086790', 'Name': '하나금융지주', 'Market': 'KOSPI'},
        {'Code': '316140', 'Name': '우리금융지주', 'Market': 'KOSPI'},
        {'Code': '024110', 'Name': '기업은행', 'Market': 'KOSPI'},
        
        # IT/통신
        {'Code': '030200', 'Name': 'KT', 'Market': 'KOSPI'},
        {'Code': '032640', 'Name': 'LG유플러스', 'Market': 'KOSPI'},
        
        # KOSDAQ 대형주
        {'Code': '035420', 'Name': 'NAVER', 'Market': 'KOSDAQ'},
        {'Code': '035900', 'Name': 'JYP Ent.', 'Market': 'KOSDAQ'},
        {'Code': '251270', 'Name': '넷마블', 'Market': 'KOSDAQ'},
        {'Code': '036570', 'Name': '엔씨소프트', 'Market': 'KOSDAQ'},
        {'Code': '035760', 'Name': 'CJ ENM', 'Market': 'KOSDAQ'},
        {'Code': '068270', 'Name': '셀트리온', 'Market': 'KOSDAQ'},
        {'Code': '095570', 'Name': 'AJ네트웍스', 'Market': 'KOSDAQ'},
        {'Code': '066970', 'Name': '엘앤에프', 'Market': 'KOSDAQ'},
        {'Code': '078340', 'Name': '컴투스', 'Market': 'KOSDAQ'},
        {'Code': '247540', 'Name': '에코프로비엠', 'Market': 'KOSDAQ'},
        {'Code': '086520', 'Name': '에코프로', 'Market': 'KOSDAQ'},
        
        # 추가 주요 종목
        {'Code': '005490', 'Name': 'POSCO', 'Market': 'KOSPI'},
        {'Code': '010130', 'Name': '고려아연', 'Market': 'KOSPI'},
        {'Code': '015760', 'Name': '한국전력', 'Market': 'KOSPI'},
        {'Code': '028300', 'Name': 'HLB', 'Market': 'KOSPI'},
        {'Code': '090430', 'Name': '아모레퍼시픽', 'Market': 'KOSPI'},
        {'Code': '161390', 'Name': '한국타이어앤테크놀로지', 'Market': 'KOSPI'},
        {'Code': '096530', 'Name': '씨젠', 'Market': 'KOSDAQ'},
        {'Code': '068760', 'Name': '셀트리온제약', 'Market': 'KOSDAQ'},
    ]
    return pd.DataFrame(default_stocks)

def search_stocks_by_name(query: str, limit: int = 20):
    """
    종목명 또는 종목코드로 검색합니다.
    전체 종목 리스트에서 로컬 검색 후, 필요시 한국투자증권 API로 확인합니다.

    Args:
        query: Search keyword (종목명 또는 종목코드)
        limit: Maximum number of results

    Returns:
        List of dicts: [{'code': '005930', 'name': '삼성전자', 'market': 'KOSPI'}, ...]
    """
    if not query or len(query) < 1:
        return []

    try:
        # 1. 전체 종목 리스트 가져오기 (KRX API 또는 기본 리스트)
        df = get_stock_dataframe()
        
        if df.empty:
            print("Warning: 종목 리스트를 불러올 수 없습니다.")
            return []
        
        # 2. 로컬에서 검색 (종목명 또는 종목코드)
        query_lower = query.lower()
        
        # 종목명 검색 (부분 일치)
        mask_name = df['Name'].str.contains(query, case=False, na=False)
        # 종목코드 검색 (부분 일치)
        mask_code = df['Code'].str.contains(query, case=False, na=False)
        
        mask = mask_name | mask_code
        results_df = df[mask].head(limit)
        
        if results_df.empty:
            # 검색 결과 없음
            return []
        
        # 3. 결과를 리스트로 변환
        results = [
            {
                'code': row['Code'],
                'name': row['Name'],
                'market': row['Market']
            }
            for _, row in results_df.iterrows()
        ]
        
        # 4. 종목코드로 직접 입력한 경우, 한국투자증권 API로 실제 종목명 확인 (선택적)
        # 이 부분은 선택적으로 실행 (API 호출 제한 고려)
        if query.isdigit() and len(query) == 6 and len(results) == 0:
            try:
                token = kis_auth.auth()
                if token:
                    info = kis_api.get_stock_info(query, token)
                    if info and info.get('name'):
                        results = [{
                            'code': info['code'],
                            'name': info['name'],
                            'market': info.get('market', 'KOSPI')
                        }]
            except:
                pass
        
        return results
        
    except Exception as e:
        print(f"Error: 종목 검색 중 오류 발생: {e}")
        return []
