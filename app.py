import streamlit as st
import yfinance as yf
import google.generativeai as genai
import plotly.graph_objects as go
import json
import requests
import xml.etree.ElementTree as ET

# --- [설정] ---
if "GEMINI_API_KEY" in st.secrets:
    GEMINI_API_KEY = st.secrets["GEMINI_API_KEY"]
else:
    st.error("설정 파일에서 API 키를 찾을 수 없습니다.")
    st.stop()

KOREA_TICKERS = {
    "코스피 지수 (KOSPI)": "^KS11",
    "코스닥 지수 (KOSDAQ)": "^KQ11",
    "KODEX 200 (ETF)": "069500.KS",
    "TIGER 200 (ETF)": "102110.KS",
    "삼성전자": "005930.KS",
    "SK하이닉스": "000660.KS"
}

st.set_page_config(page_title="K-Market Sentinel", page_icon="🇰🇷", layout="wide")

# --- [함수] 데이터 수집 및 분석 ---

def get_google_news_rss(search_query):
    news_list = []
    try:
        url = f"https://news.google.com/rss/search?q={search_query}&hl=ko&gl=KR&ceid=KR:ko"
        response = requests.get(url)
        root = ET.fromstring(response.content)
        for item in root.findall('.//item')[:20]:
            title = item.find('title').text
            link = item.find('link').text
            source = title.rsplit(" - ", 1)[-1] if " - " in title else "금융 뉴스"
            title = title.rsplit(" - ", 1)[0] if " - " in title else title
            news_list.append({"title": title, "link": link, "source": source})
    except Exception as e:
        st.error(f"뉴스 수집 중 오류: {e}")
    return news_list

def calculate_volatility(df):
    df['MA20'] = df['Close'].rolling(window=20).mean()
    df['std'] = df['Close'].rolling(window=20).std()
    df['Upper'] = df['MA20'] + (df['std'] * 2)
    df['Lower'] = df['MA20'] - (df['std'] * 2)
    
    current_price = df['Close'].iloc[-1]
    upper_limit = df['Upper'].iloc[-1]
    lower_limit = df['Lower'].iloc[-1]
    prev_price = df['Close'].iloc[-2]
    change_rate = ((current_price - prev_price) / prev_price) * 100
    
    return current_price, change_rate, upper_limit, lower_limit

def analyze_combined_market(news_list, source_name, stats):
    """뉴스 감성과 기술적 지표를 결합한 고도화된 분석"""
    genai.configure(api_key=GEMINI_API_KEY)
    model = genai.GenerativeModel('gemini-3-flash-preview')
    
    news_text = "\n".join([f"- {n['title']}" for n in news_list]) if news_list else "최근 관련 기사 없음"
    
    prompt = f"""
    너는 데이터의 냉철함과 뉴스의 흐름을 동시에 읽는 '전설적인 헤지펀드 매니저'야. 
    숫자(데이터)와 심리(뉴스)가 충돌할 때 그 이면을 파헤쳐서 투자자에게 명확한 가이드를 줘.

    [실시간 데이터]
    - 종목: {source_name}
    - 현재가: {stats['current']:,.2f} / 변동률: {stats['change']:.2f}%
    - 통계적 범위: {stats['low']:,.2f}(하단) ~ {stats['high']:,.2f}(상단)

    [최신 뉴스 20건]
    {news_text}

    [분석 가이드라인]
    1. **데이터 vs 뉴스 매칭**: 주가가 상단 근처인데 뉴스가 긍정적이라면, '이유 있는 상승'인지 '막바지 불꽃'인지 구분해.
    2. **요약 섹션**: 뉴스 내용과 수치 데이터를 통합해서 현재 상황을 3줄로 정리해. 어려운 용어는 빼되 통찰력 있게 써.
    3. **방향성 및 스탠스**: 단순히 독설만 하지 말고, 향후 방향성을 예측하고 '지금 당장 어떤 포지션을 취해야 할지(매수/홀딩/매도)'를 가감 없이 명령조로 말해줘.

    반드시 아래 JSON 포맷으로 응답해:
    {{
        "score": 점수(0~100),
        "integrated_summary": "데이터와 뉴스를 통합한 날카로운 3줄 요약",
        "future_stance": "향후 방향성 예측 및 구체적인 투자 자세"
    }}
    """
    
    try:
        response = model.generate_content(prompt)
        clean_text = response.text.strip()
        if "{" in clean_text:
            clean_text = clean_text[clean_text.find("{"):clean_text.rfind("}")+1]
        return json.loads(clean_text)
    except:
        return {"score": 50, "integrated_summary": "데이터 분석 중 에러가 발생했습니다.", "future_stance": "다시 분석을 시도해주세요."}

# --- [UI] ---
st.title("🇰🇷 K-Market Sentinel")
st.markdown("### 🤖 데이터의 냉철함과 뉴스의 흐름을 융합한 AI 분석")

with st.sidebar:
    st.header("🔍 분석 설정")
    selected_name = st.selectbox("분석 종목 선택", list(KOREA_TICKERS.keys()))
    ticker_symbol = KOREA_TICKERS[selected_name]
    if st.button("통합 분석 시작 🚀"):
        st.session_state['run_k_analysis'] = True

if st.session_state.get('run_k_analysis'):
    with st.spinner("수학적 지표와 수십 개의 뉴스를 대조 분석 중입니다..."):
        stock = yf.Ticker(ticker_symbol)
        df = stock.history(period="6mo")
        news_list = get_google_news_rss(f"{selected_name} 주가 시황")
        
        if not df.empty:
            cur, chg, high, low = calculate_volatility(df)
            stats_data = {'current': cur, 'change': chg, 'high': high, 'low': low}
            ai_result = analyze_combined_market(news_list, selected_name, stats_data)
            
            col1, col2 = st.columns([2, 1])
            with col1:
                st.subheader(f"📊 {selected_name} 추세 및 통계 범위")
                fig = go.Figure()
                fig.add_trace(go.Candlestick(x=df.index, open=df['Open'], high=df['High'], low=df['Low'], close=df['Close'], name="주가"))
                fig.add_trace(go.Scatter(x=df.index, y=df['Upper'], name="통계적 상단", line=dict(color='rgba(255,0,0,0.3)', dash='dash')))
                fig.add_trace(go.Scatter(x=df.index, y=df['Lower'], name="통계적 하단", line=dict(color='rgba(0,0,255,0.3)', dash='dash')))
                fig.update_layout(xaxis_rangeslider_visible=False, height=500, margin=dict(l=0, r=0, t=30, b=0))
                st.plotly_chart(fig, use_container_width=True)
                st.info(f"🔮 **수학적 분석:** 현재가는 {cur:,.0f}원이며, 통계적 상단 대비 {(cur/high*100)-100:.1f}% 위치에 있습니다.")

            with col2:
                st.subheader("🕵️ AI 통합 분석 리포트")
                st.metric(label="시장 통합 점수", value=f"{ai_result['score']}점", delta=f"{chg:.2f}%")
                
                st.markdown("#### 📝 뉴스와 데이터 통합 요약")
                st.write(ai_result['integrated_summary'])
                
                st.markdown("#### 🔥 향후 방향성 및 투자 자세")
                st.warning(ai_result['future_stance'])

            with st.expander("🔗 분석에 활용된 실시간 뉴스"):
                if news_list:
                    for n in news_list: st.markdown(f"- [{n['title']}]({n['link']}) ({n['source']})")
                else: st.write("뉴스를 가져오지 못했습니다.")