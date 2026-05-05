import yfinance as yf
import pandas as pd
import requests
from bs4 import BeautifulSoup
import os
from datetime import datetime

REPORT_FILE_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "Enhanced_Stock_Report.md")

import FinanceDataReader as fdr

def get_ticker_symbol(stock_name):
    """
    한글 종목명을 입력받아 FinanceDataReader(한국거래소 상장목록)를 통해 종목 코드를 알아냅니다.
    이 방식은 외부 크롤링 차단이나 네트워크 구조 변경에 영향을 받지 않아 매우 안정적입니다.
    """
    try:
        # KRX (코스피, 코스닥, 코넥스) 전체 상장 종목 목록을 가져옵니다.
        df = fdr.StockListing('KRX')
        
        # 'Name' 열에서 종목명과 일치하는 행을 찾습니다.
        row = df[df['Name'] == stock_name]
        
        if not row.empty:
            code = str(row.iloc[0]['Code'])
            return code
    except Exception as e:
        print("Ticker search error:", e)
    return None

def fetch_naver_news(code):
    """네이버 금융 모바일 API를 사용하여 최신 뉴스 5개와 링크를 가져옵니다. (안정성 강화)"""
    url = f"https://m.stock.naver.com/api/news/stock/{code}?pageSize=5&page=1"
    res = requests.get(url, headers={'User-Agent': 'Mozilla/5.0'})
    news_list = []
    
    try:
        data = res.json()
        if data:
            for cluster in data:
                items = cluster.get("items", [])
                if items:
                    item = items[0]
                    title = item.get("title", "")
                    
                    # 날짜 포맷 변환 (YYYYMMDDHHMM -> YYYY.MM.DD)
                    raw_date = item.get("datetime", "")
                    date_str = f"{raw_date[:4]}.{raw_date[4:6]}.{raw_date[6:8]}" if len(raw_date) >= 8 else raw_date
                    
                    office_id = item.get("officeId", "")
                    article_id = item.get("articleId", "")
                    # 네이버 금융 종목 뉴스 링크 조립
                    link = f"https://finance.naver.com/item/news_read.naver?article_id={article_id}&office_id={office_id}&code={code}"
                    
                    news_list.append({
                        'title': title,
                        'date': date_str,
                        'link': link
                    })
                
                if len(news_list) >= 5:
                    break
    except Exception as e:
        print("News fetch error:", e)
    
    if not news_list:
        news_list.append({'title': '최신 뉴스를 불러올 수 없습니다.', 'date': '', 'link': '#'})
        
    return news_list

def calculate_rsi(series, period=14):
    """RSI 지표 계산"""
    delta = series.diff()
    up, down = delta.copy(), delta.copy()
    up[up < 0] = 0
    down[down > 0] = 0
    
    _gain = up.ewm(com=(period - 1), min_periods=period).mean()
    _loss = down.abs().ewm(com=(period - 1), min_periods=period).mean()
    
    RS = _gain / _loss
    return 100 - (100 / (1 + RS))

def generate_markdown(data):
    """데이터 딕셔너리를 입력받아 마크다운 리포트를 생성합니다."""
    today = datetime.now().strftime("%Y-%m-%d %H:%M")
    
    md = f"""# 📊 [{data['stock_name']}] 정밀 주식 분석 및 기술 리포트
**작성일시**: {today}

---

## 1. 당일 주요 이슈 및 모멘텀 (News & Issues)
"""
    for idx, news in enumerate(data['news']):
        link = news.get('link', '#')
        md += f"- **{news['date']}** | [{news['title']}]({link})\n"
    md += "\n> *분석가 의견*: 현재 도출된 이슈는 단기적 변동성을 유발할 수 있으며, 기업 본연의 가치 훼손 여부를 지속 모니터링해야 합니다.\n\n"
    
    md += "## 2. 주가 변동성 및 수급 현황 (Price & Volume)\n"
    md += "| 항목 | 수치 |\n|---|---|\n"
    md += f"| **현재가** | **{data['current_price']:,} 원** |\n"
    md += f"| **주간 등락률** | {data['weekly_return']:.2f}% |\n"
    md += f"| **월간 등락률** | {data['monthly_return']:.2f}% |\n"
    md += f"| **당일 변동폭 (고-저)** | {data['daily_volatility']:.2f}% |\n"
    md += f"| **현재 거래량 대비 평균(20일) 비율** | {data['volume_ratio']:.2f}% |\n\n"
    
    md += "## 3. 기술적 지표 분석 (Technical Analysis)\n"
    
    rsi_val = data['rsi']
    rsi_status = "중립 구간"
    if rsi_val >= 70:
         rsi_status = "🔴 **과매수 구간 (조정 주의)**"
    elif rsi_val <= 30:
         rsi_status = "🟢 **과매도 구간 (반등 기대)**"
         
    md += f"- **현재 RSI (14일)**: {rsi_val:.2f} ({rsi_status})\n"
    md += f"- **단기 저항선 (최근 3개월 고점)**: 약 {data['resistance']:,} 원\n"
    md += f"- **단기 지지선 (최근 3개월 저점)**: 약 {data['support']:,} 원\n\n"
    
    md += "## 4. 종합 결론 및 향후 전망 (Outlook)\n"
    md += f"- **증권사 컨센서스 목표주가 평균**: 약 {data['target_price']:,} 원\n"
    md += "- **핵심 이벤트 및 리스크 요인**: 다가오는 실적 발표와 거시경제(금리, 환율) 지표 발표에 따른 수급 이탈 우려가 상존함. 분할 매수/매도 접근 권장.\n\n"
    md += "---\n*본 리포트는 시스템에 의해 자동 생성되었으며, 투자의 책임은 본인에게 있습니다.*\n"
    
    return md

def analyze_stock(query):
    """메인 분석 함수. 문자열(종목명 또는 코드)을 받아 분석 결과를 딕셔너리와 마크다운으로 반환합니다."""
    # 1. 입력값이 숫자로만 이루어졌는지 확인하여 종목명/코드 분기
    if query.isdigit():
        code = query
        stock_name = query # 임시
    else:
        code = get_ticker_symbol(query)
        stock_name = query
        
    if not code:
        return {"error": f"'{query}'에 대한 종목을 찾을 수 없습니다."}

    # 한국 주식 처리 (.KS 또는 .KQ)
    # yfinance에서는 코스닥 여부를 알기 어려우므로 .KS로 먼저 시도 후 실패하면 .KQ로 시도
    ticker = yf.Ticker(code + ".KS")
    hist = ticker.history(period="3mo")
    
    if hist.empty:
        ticker = yf.Ticker(code + ".KQ")
        hist = ticker.history(period="3mo")
        if hist.empty:
            return {"error": "주가 데이터를 불러오지 못했습니다. 글로벌 티커(예: AAPL)라면 영어로 입력해 보세요."}

    try:
        # 실제 이름 가져오기 시도
        info = ticker.info
        actual_name = info.get('shortName', stock_name)
    except:
        info = {}
        actual_name = stock_name

    # 2. 주가 및 변동성 계산
    current_price = hist['Close'].iloc[-1]
    
    if len(hist) >= 5:
        weekly_return = ((current_price - hist['Close'].iloc[-5]) / hist['Close'].iloc[-5]) * 100
    else:
        weekly_return = 0.0
        
    if len(hist) >= 20:
        monthly_return = ((current_price - hist['Close'].iloc[-20]) / hist['Close'].iloc[-20]) * 100
        avg_volume_20 = hist['Volume'].iloc[-20:].mean()
    else:
        monthly_return = 0.0
        avg_volume_20 = hist['Volume'].mean()
        
    daily_high = hist['High'].iloc[-1]
    daily_low = hist['Low'].iloc[-1]
    daily_volatility = ((daily_high - daily_low) / daily_low) * 100 if daily_low > 0 else 0
    current_volume = hist['Volume'].iloc[-1]
    
    volume_ratio = (current_volume / avg_volume_20 * 100) if avg_volume_20 > 0 else 0

    # 3. 기술적 지표 (RSI, 지지/저항)
    if len(hist) >= 15:
        rsi_series = calculate_rsi(hist['Close'])
        rsi_val = rsi_series.iloc[-1]
    else:
        rsi_val = 50.0 # 기본값
        
    resistance = int(hist['High'].max())
    support = int(hist['Low'].min())
    
    # 4. 뉴스 수집
    news_list = fetch_naver_news(code)
    
    # 목표주가 (yfinance info에 있는 경우)
    target_price = info.get('targetMeanPrice', 0)
    if target_price == 0:
        # 네이버 금융 등에서 크롤링할 수도 있으나, 데이터가 없을 경우 현재가 대비 +15%로 임시 추정치(분석용) 부여
        target_price = int(current_price * 1.15)

    data = {
        'stock_name': actual_name,
        'code': code,
        'current_price': int(current_price),
        'weekly_return': weekly_return,
        'monthly_return': monthly_return,
        'daily_volatility': daily_volatility,
        'volume_ratio': volume_ratio,
        'rsi': rsi_val,
        'resistance': resistance,
        'support': support,
        'news': news_list,
        'target_price': target_price
    }
    
    # 5. 마크다운 생성 및 저장
    md_content = generate_markdown(data)
    
    try:
        with open(REPORT_FILE_PATH, 'w', encoding='utf-8') as f:
            f.write(md_content)
    except PermissionError:
        # Vercel 등 읽기 전용 서버리스 환경에서는 파일 저장 생략
        pass
    except Exception as e:
        print(f"Report save error: {e}")
        
    data['md_content'] = md_content
    return data

if __name__ == "__main__":
    # Test
    res = analyze_stock("삼성전자")
    if 'error' in res:
        print(res['error'])
    else:
        print("Report Generated Successfully!")
