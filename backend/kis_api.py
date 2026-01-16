import requests
import json
import pandas as pd
from datetime import datetime, timedelta
import kis_auth

# Load secrets from kis_auth
SECRETS = kis_auth.SECRETS
APP_KEY = SECRETS.get("APP_KEY", "DUMMY")
APP_SECRET = SECRETS.get("APP_SECRET", "DUMMY")
CANO = SECRETS.get("CANO", "00000000")
ACNT_PRDT_CD = SECRETS.get("ACNT_PRDT_CD", "01")

URL_BASE = kis_auth.URL_BASE

# 실투자/모의투자 구분 (URL로 판단)
IS_REAL_TRADING = "openapi.koreainvestment.com" in URL_BASE

# tr_id 설정 (실투자: TTTC..., 모의투자: VTTC...)
TR_ID_BALANCE = "TTTC8434R" if IS_REAL_TRADING else "VTTC8434R"
TR_ID_BUY = "TTTC0802U" if IS_REAL_TRADING else "VTTC0802U"
TR_ID_SELL = "TTTC0801U" if IS_REAL_TRADING else "VTTC0801U"

def get_stock_info(code, token):
    """
    종목코드로 종목 정보를 조회합니다 (현재가, 종목명 등).
    Returns: dict with 'price', 'name', 'market' or None
    """
    path = "uapi/domestic-stock/v1/quotations/inquire-price"
    url = f"{URL_BASE}/{path}"
    
    headers = kis_auth.get_auth_headers(token)
    headers["tr_id"] = "FHKST01010100"
    headers["custtype"] = "P"  # 모의투자
    
    params = {
        "fid_cond_mrkt_div_code": "J",
        "fid_input_iscd": code
    }
    
    res = requests.get(url, headers=headers, params=params)
    
    if res.status_code == 200:
        data = res.json()
        if data['rt_cd'] == '0':
            output = data['output']
            return {
                'code': code,
                'name': output.get('hts_kor_isnm', ''),  # 종목명
                'price': int(output.get('stck_prpr', 0)),
                'market': 'KOSPI' if output.get('rprs_mrkt_kor_name', '').find('코스피') >= 0 else 'KOSDAQ'
            }
        else:
            return None
    else:
        return None

def get_current_price(code, token):
    """
    Fetches the current price of a stock.
    Returns the price as an integer.
    """
    info = get_stock_info(code, token)
    if info:
        return info['price']
    return None

def get_previous_close_price(code, token):
    """
    전날 종가를 조회합니다.
    Returns: int (전날 종가) or None
    """
    try:
        df = get_daily_ohlcv(code, token)
        if df is not None and not df.empty and len(df) >= 1:
            # 마지막 행이 가장 최근 날짜 (정렬되어 있음)
            previous_close = int(df.iloc[-1]['Close'])
            return previous_close
        return None
    except Exception as e:
        return None

def search_stocks_by_name_kis(query, token, limit=20):
    """
    한국투자증권 API를 사용하여 종목을 검색합니다.
    
    전략:
    1. 입력이 6자리 숫자면 종목코드로 직접 조회
    2. 주요 대형주 종목코드들을 조회하여 종목명에 검색어가 포함된 것 찾기
    3. API 호출 제한을 고려하여 제한적으로만 검색
    """
    results = []
    
    # 1. 종목코드로 직접 조회 (가장 빠름)
    if query.isdigit() and len(query) == 6:
        try:
            info = get_stock_info(query, token)
            if info and info.get('name'):
                results.append({
                    'code': info['code'],
                    'name': info['name'],
                    'market': info.get('market', 'KOSPI')
                })
                return results
        except:
            pass
    
    # 2. 주요 대형주 종목코드 목록 (한국투자증권 API로 조회)
    # 주의: API 호출 제한이 있으므로 주요 종목만 검색
    major_stocks = [
        # KOSPI 대형주
        ('005930', '삼성전자'), ('000660', 'SK하이닉스'), ('035720', '카카오'),
        ('005380', '현대차'), ('051910', 'LG화학'), ('006400', '삼성SDI'),
        ('028260', '삼성물산'), ('105560', 'KB금융'), ('055550', '신한지주'),
        ('003670', '포스코홀딩스'), ('096770', 'SK이노베이션'), ('032830', '삼성생명'),
        ('207940', '삼성바이오로직스'), ('012330', '현대모비스'), ('066570', 'LG전자'),
        ('034730', 'SK'), ('003550', 'LG'), ('017670', 'SK텔레콤'),
        ('009150', '삼성전기'), ('000270', '기아'), ('018260', '삼성에스디에스'),
        ('323410', '카카오뱅크'), ('329180', 'HD현대중공업'), ('259960', '크래프톤'),
        # KOSDAQ 대형주
        ('035420', 'NAVER'), ('035900', 'JYP Ent.'), ('251270', '넷마블'),
        ('036570', '엔씨소프트'), ('068270', '셀트리온'), ('095570', 'AJ네트웍스'),
        ('066970', '엘앤에프'), ('078340', '컴투스'),
    ]
    
    query_lower = query.lower()
    
    # 먼저 종목명에 검색어가 포함된 종목코드들을 찾기
    matching_codes = [code for code, name in major_stocks if query_lower in name.lower() or query in code]
    
    # 매칭된 종목들을 API로 조회
    for code in matching_codes[:limit]:
        try:
            info = get_stock_info(code, token)
            if info and info.get('name'):
                if query_lower in info['name'].lower() or query in code:
                    results.append({
                        'code': info['code'],
                        'name': info['name'],
                        'market': info.get('market', 'KOSPI')
                    })
                    if len(results) >= limit:
                        break
        except:
            continue
    
    # 매칭된 것이 없으면 주요 종목들을 순차적으로 조회 (제한적)
    if len(results) == 0:
        for code, _ in major_stocks[:min(10, limit)]:  # 최대 10개만 조회
            try:
                info = get_stock_info(code, token)
                if info and info.get('name'):
                    if query_lower in info['name'].lower():
                        results.append({
                            'code': info['code'],
                            'name': info['name'],
                            'market': info.get('market', 'KOSPI')
                        })
                        if len(results) >= limit:
                            break
            except:
                continue
    
    return results

def get_daily_ohlcv(code, token, timeframe='D'):
    """
    Fetches daily OHLCV data for strategy calculation.
    Target: 30 days of data to calculate ATR safe enough.
    Returns a DataFrame.
    """
    path = "uapi/domestic-stock/v1/quotations/inquire-daily-price"
    url = f"{URL_BASE}/{path}"
    
    headers = kis_auth.get_auth_headers(token)
    headers["tr_id"] = "FHKST01010400"
    
    params = {
        "fid_cond_mrkt_div_code": "J",
        "fid_input_iscd": code,
        "fid_input_date_1": (datetime.now() - timedelta(days=30)).strftime("%Y%m%d"), # Start date ~30 days ago
        "fid_input_date_2": datetime.now().strftime("%Y%m%d"), # End date today
        "fid_period_div_code": "D", # D: Day
        "fid_org_adj_prc": "1" # Adjusted price
    }
    
    res = requests.get(url, headers=headers, params=params)
    
    if res.status_code == 200:
        data = res.json()
        if data['rt_cd'] == '0':
            items = data['output']
            df = pd.DataFrame(items)
            # Rename columns for convenience
            df = df.rename(columns={
                'stck_bsop_date': 'Date',
                'stck_oprc': 'Open',
                'stck_hgpr': 'High',
                'stck_lwpr': 'Low',
                'stck_clpr': 'Close',
                'acml_vol': 'Volume'
            })
            # Convert numeric columns
            cols = ['Open', 'High', 'Low', 'Close', 'Volume']
            df[cols] = df[cols].apply(pd.to_numeric)
            df['Date'] = pd.to_datetime(df['Date'], format='%Y%m%d')
            df = df.sort_values('Date')
            return df
        else:
            print(f"Error fetching history: {data['msg1']}")
            return None
    else:
        print(f"Request failed: {res.status_code}")
        return None

def get_minute_ohlcv(code, token, time="093000"):
    """
    Fetches minute candles.
    We need this to calculate the High/Low of the first 14 minutes.
    tr_id: FHKST01010300 (Domestic Stock Minute)
    """
    path = "uapi/domestic-stock/v1/quotations/inquire-time-itemchartprice"
    url = f"{URL_BASE}/{path}"
    
    headers = kis_auth.get_auth_headers(token)
    headers["tr_id"] = "FHKST01010300"
    
    params = {
        "fid_etc_cls_code": "",
        "fid_cond_mrkt_div_code": "J",
        "fid_input_iscd": code,
        "fid_input_hour_1": time, # HHMMSS, reference time for latest data
        "fid_pw_data_incu_yn": "Y" # Include past data
    }
    
    res = requests.get(url, headers=headers, params=params)
    
    if res.status_code == 200:
        data = res.json()
        if data['rt_cd'] == '0':
            items = data.get('output2', [])  # output2 contains the candle list
            if not items:
                print(f"[DEBUG] get_minute_ohlcv: output2 is empty")
                return None
            df = pd.DataFrame(items)
            
            # Columns: stck_bsop_date(Date), stck_cntg_hour(Time), stck_prpr(Close), stck_oprc(Open), stck_hgpr(High), stck_lwpr(Low)
            df = df.rename(columns={
                'stck_bsop_date': 'Date',
                'stck_cntg_hour': 'Time',
                'stck_oprc': 'Open',
                'stck_hgpr': 'High',
                'stck_lwpr': 'Low',
                'stck_prpr': 'Close',
                'acml_vol': 'Volume'
            })
            
            cols = ['Open', 'High', 'Low', 'Close', 'Volume']
            df[cols] = df[cols].apply(pd.to_numeric)
            
            # Combine Date and Time
            df['Datetime'] = pd.to_datetime(df['Date'] + df['Time'], format='%Y%m%d%H%M%S')
            df = df.sort_values('Datetime')
            return df
        else:
            # st.error(f"Error fetching minute candles: {data['msg1']}")
            return None
    else:
        # st.error(f"Request failed: {res.status_code}")
        return None

def get_balance(token):
    """
    Fetches account balance (deposit).
    """
    path = "uapi/domestic-stock/v1/trading/inquire-balance"
    url = f"{URL_BASE}/{path}"

    headers = kis_auth.get_auth_headers(token)
    headers["tr_id"] = TR_ID_BALANCE  # 실투자/모의투자 자동 구분

    params = {
        "CANO": CANO,
        "ACNT_PRDT_CD": ACNT_PRDT_CD,
        "AFHR_FLPR_YN": "N",
        "OFL_YN": "",
        "INQR_DVSN": "02",
        "UNPR_DVSN": "01",
        "FUND_STTL_ICLD_YN": "N",
        "FNCG_AMT_AUTO_RDPT_YN": "N",
        "PRCS_DVSN": "00",
        "CTX_AREA_FK100": "",
        "CTX_AREA_NK100": ""
    }

    res = requests.get(url, headers=headers, params=params)

    if res.status_code == 200:
        data = res.json()
        if data['rt_cd'] == '0':
            output2 = data['output2'][0]
            # 디버그: 잔고 관련 필드 확인
            print(f"[DEBUG] get_balance output2 fields:")
            print(f"  - dnca_tot_amt (예탁금총액): {output2.get('dnca_tot_amt')}")
            print(f"  - nrcvb_buy_amt (미수없는매수가능): {output2.get('nrcvb_buy_amt')}")
            print(f"  - prvs_rcdl_excc_amt (가수도정산금액): {output2.get('prvs_rcdl_excc_amt')}")
            print(f"  - scts_evlu_amt (유가평가금액): {output2.get('scts_evlu_amt')}")
            print(f"  - tot_evlu_amt (총평가금액): {output2.get('tot_evlu_amt')}")

            # 실제 주문 가능 금액 반환
            # 모의투자에서는 nrcvb_buy_amt가 None이므로 prvs_rcdl_excc_amt(가수도정산금액) 사용
            # 장 마감 후에는 정산 전까지 0으로 표시될 수 있으므로 tot_evlu_amt(총평가금액)도 확인
            prvs = int(output2.get('prvs_rcdl_excc_amt') or 0)
            nrcvb = int(output2.get('nrcvb_buy_amt') or 0)
            dnca = int(output2.get('dnca_tot_amt') or 0)
            tot_evlu = int(output2.get('tot_evlu_amt') or 0)

            # 우선순위: 가수도정산금액 > 미수없는매수가능 > 예탁금총액 > 총평가금액
            available = prvs or nrcvb or dnca or tot_evlu
            print(f"[DEBUG] Selected balance: {available} (prvs={prvs}, nrcvb={nrcvb}, dnca={dnca}, tot_evlu={tot_evlu})")
            return available
        else:
            print(f"Error fetching balance: {data['msg1']}")
            return 0
    else:
        print(f"Request failed: {res.status_code}")
        return 0


def get_stock_holdings(token, target_code=None):
    """
    보유 주식 목록을 조회합니다.

    Args:
        token: 인증 토큰
        target_code: 특정 종목코드만 조회할 경우 (선택)

    Returns:
        list: 보유 종목 리스트 [{'code': ..., 'name': ..., 'qty': ..., 'avg_price': ..., 'current_price': ...}, ...]
        특정 종목 조회 시: dict or None
    """
    path = "uapi/domestic-stock/v1/trading/inquire-balance"
    url = f"{URL_BASE}/{path}"

    headers = kis_auth.get_auth_headers(token)
    headers["tr_id"] = TR_ID_BALANCE  # 실투자/모의투자 자동 구분

    params = {
        "CANO": CANO,
        "ACNT_PRDT_CD": ACNT_PRDT_CD,
        "AFHR_FLPR_YN": "N",
        "OFL_YN": "",
        "INQR_DVSN": "02",
        "UNPR_DVSN": "01",
        "FUND_STTL_ICLD_YN": "N",
        "FNCG_AMT_AUTO_RDPT_YN": "N",
        "PRCS_DVSN": "00",
        "CTX_AREA_FK100": "",
        "CTX_AREA_NK100": ""
    }

    res = requests.get(url, headers=headers, params=params)

    if res.status_code == 200:
        data = res.json()
        print(f"[DEBUG] get_stock_holdings response: rt_cd={data.get('rt_cd')}, msg1={data.get('msg1')}")
        print(f"[DEBUG] output1 count: {len(data.get('output1', []))}")

        if data['rt_cd'] == '0':
            holdings = []
            for item in data.get('output1', []):
                # hldg_qty: 보유수량, prdt_name: 종목명, pdno: 종목코드
                qty = int(item.get('hldg_qty', 0))
                print(f"[DEBUG] Item: code={item.get('pdno')}, name={item.get('prdt_name')}, qty={qty}")
                if qty > 0:
                    holding = {
                        'code': item.get('pdno', ''),
                        'name': item.get('prdt_name', ''),
                        'qty': qty,
                        'avg_price': int(float(item.get('pchs_avg_pric', 0))),  # 매입평균가 (float 처리)
                        'current_price': int(item.get('prpr', 0)),  # 현재가
                        'profit_loss': int(item.get('evlu_pfls_amt', 0)),  # 평가손익
                        'profit_loss_pct': float(item.get('evlu_pfls_rt', 0))  # 수익률
                    }
                    holdings.append(holding)

            print(f"[DEBUG] Total holdings found: {len(holdings)}")

            # 특정 종목만 조회
            if target_code:
                for h in holdings:
                    if h['code'] == target_code:
                        print(f"[DEBUG] Found target: {h}")
                        return h
                print(f"[DEBUG] Target {target_code} not found in holdings")
                return None

            return holdings
        else:
            print(f"Error fetching holdings: {data['msg1']}")
            return [] if not target_code else None
    else:
        print(f"Request failed: {res.status_code}")
        return [] if not target_code else None

def buy_market_order(code, quantity, token):
    """
    Places a market buy order.
    """
    path = "uapi/domestic-stock/v1/trading/order-cash"
    url = f"{URL_BASE}/{path}"

    headers = kis_auth.get_auth_headers(token)
    headers["tr_id"] = TR_ID_BUY  # 실투자/모의투자 자동 구분

    data = {
        "CANO": CANO,
        "ACNT_PRDT_CD": ACNT_PRDT_CD,
        "PDNO": code,
        "ORD_DVSN": "01", # 01: Market
        "ORD_QTY": str(quantity),
        "ORD_UNPR": "0",
    }

    print(f"[DEBUG] buy_market_order: code={code}, qty={quantity}")
    res = requests.post(url, headers=headers, data=json.dumps(data))
    print(f"[DEBUG] buy_market_order response: status={res.status_code}")

    if res.status_code == 200:
        d = res.json()
        print(f"[DEBUG] buy_market_order result: rt_cd={d.get('rt_cd')}, msg1={d.get('msg1')}, output={d.get('output')}")
        if d['rt_cd'] == '0':
            return d
        else:
            return {'rt_cd': '1', 'msg1': d['msg1']}
    return {'rt_cd': '1', 'msg1': f"Request Failed: {res.status_code}"}

def sell_market_order(code, quantity, token):
    """
    Places a market sell order.
    """
    path = "uapi/domestic-stock/v1/trading/order-cash"
    url = f"{URL_BASE}/{path}"
    
    headers = kis_auth.get_auth_headers(token)
    headers["tr_id"] = TR_ID_SELL  # 실투자/모의투자 자동 구분
    
    data = {
        "CANO": CANO,
        "ACNT_PRDT_CD": ACNT_PRDT_CD,
        "PDNO": code,
        "ORD_DVSN": "01", # Market
        "ORD_QTY": str(quantity),
        "ORD_UNPR": "0",
    }
    
    res = requests.post(url, headers=headers, data=json.dumps(data))
    
    if res.status_code == 200:
        d = res.json()
        if d['rt_cd'] == '0':
            return d
        else:
            return {'rt_cd': '1', 'msg1': d['msg1']}
    return {'rt_cd': '1', 'msg1': f"Request Failed: {res.status_code}"}
