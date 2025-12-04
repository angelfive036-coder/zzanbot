import streamlit as st
import ccxt
import pandas as pd
import time
from datetime import datetime

# ==========================================
# 됴디횽아 Mobile Bot V1.0 (Streamlit Ver)
# ==========================================

# 페이지 설정 (가장 먼저 와야 함)
st.set_page_config(page_title="됴디횽아 모바일 봇", layout="wide", page_icon="🧸")

# 스타일 설정
st.markdown("""
    <style>
    .stButton>button { width: 100%; border-radius: 5px; font-weight: bold; }
    div[data-testid="stMetricValue"] { font-size: 1.5rem; }
    </style>
    """, unsafe_allow_html=True)

# 1. 바이낸스 연결 함수 (캐싱하여 속도 향상)
@st.cache_resource
def init_exchange(api_key, secret_key):
    try:
        return ccxt.binance({
            'apiKey': api_key,
            'secret': secret_key,
            'options': {'defaultType': 'future'}
        })
    except:
        return None

# 2. 사이드바: 설정 및 로그인
with st.sidebar:
    st.title("⚙️ 설정")
    # Streamlit Secrets에서 키를 가져오거나 직접 입력
    if 'binance_api_key' in st.secrets:
        api_key = st.secrets['binance_api_key']
        secret_key = st.secrets['binance_secret_key']
        st.success("API 키가 안전하게 로드되었습니다! ✅")
    else:
        api_key = st.text_input("Binance Access Key", type="password")
        secret_key = st.text_input("Binance Secret Key", type="password")
    
    refresh_rate = st.slider("새로고침 주기 (초)", 5, 60, 10)
    
    if st.button("🔄 수동 새로고침"):
        st.rerun()

# 메인 로직 시작
if not api_key or not secret_key:
    st.warning("👈 왼쪽 사이드바에 API 키를 입력해주세요.")
    st.stop()

exchange = init_exchange(api_key, secret_key)

try:
    # 3. 데이터 가져오기
    balance_data = exchange.fetch_balance({'type': 'future'})
    usdt_balance = balance_data['USDT']['total']
    positions = exchange.fetch_positions()
    
    # 4. 상단 현황판 (Balance)
    st.title("🧸 됴디횽아 Profit Master")
    col1, col2 = st.columns(2)
    col1.metric("💰 총 자산 (USDT)", f"${usdt_balance:,.2f}")
    
    # 미실현 손익 합계 계산
    total_upnl = sum([float(p['unrealizedPnl']) for p in positions if float(p['contracts']) != 0])
    col2.metric("📊 총 미실현 손익", f"{total_upnl:+.2f} USDT", delta_color="normal")

    st.divider()

    # 5. 보유 포지션 카드 만들기
    active_positions = [p for p in positions if float(p['contracts']) != 0]

    if not active_positions:
        st.info("💤 현재 보유 중인 포지션이 없습니다.")
    else:
        st.subheader("🔥 보유 포지션 현황")
        for p in active_positions:
            symbol = p['symbol']
            side = "LONG" if float(p['positionAmt']) > 0 else "SHORT"
            amt = float(p['positionAmt'])
            entry = float(p['entryPrice'])
            mark_price = float(p['markPrice'])
            leverage = p['leverage']
            upnl = float(p['unrealizedPnl'])
            roe = (upnl / float(p['initialMargin'])) * 100 if float(p['initialMargin']) != 0 else 0
            
            # 카드 디자인
            with st.container():
                c1, c2, c3 = st.columns([2, 1, 1])
                color = "green" if side == "LONG" else "red"
                c1.markdown(f"### :{color}[{side}] {symbol} x{leverage}")
                c2.metric("수익률", f"{roe:+.2f}%")
                c3.metric("수익금", f"{upnl:+.2f}")
                
                # 청산 버튼 영역
                with st.expander(f"🛠️ {symbol} 관리하기"):
                    ratio = st.slider(f"{symbol} 청산 비율", 10, 100, 100, key=f"slide_{symbol}")
                    if st.button(f"🚨 {symbol} {ratio}% 청산", key=f"btn_{symbol}"):
                        try:
                            # 시장가 청산 로직
                            close_side = 'sell' if side == 'LONG' else 'buy'
                            qty = abs(amt) * (ratio / 100.0)
                            exchange.create_market_order(symbol, close_side, qty, params={'reduceOnly': True})
                            st.success(f"{symbol} 청산 주문 전송 완료!")
                            time.sleep(1)
                            st.rerun()
                        except Exception as e:
                            st.error(f"에러: {e}")
                st.divider()

    # 6. 신규 주문 (간단 버전)
    with st.expander("⚡ 신규 주문 넣기 (Manual Trade)"):
        col_sym, col_side, col_amt = st.columns(3)
        target_symbol = col_sym.selectbox("코인 선택", ["XRP/USDT", "BTC/USDT", "ETH/USDT", "SOL/USDT", "DOGE/USDT"])
        target_side = col_side.selectbox("포지션", ["LONG (Buy)", "SHORT (Sell)"])
        target_leverage = st.slider("레버리지", 1, 50, 5)
        input_type = st.radio("주문 방식", ["금액(USDT)", "비율(%)"], horizontal=True)
        input_val = st.number_input("주문 값", min_value=1.0, value=10.0)
        
        if st.button("🚀 주문 전송"):
            try:
                exchange.set_leverage(target_leverage, target_symbol)
                price = exchange.fetch_ticker(target_symbol)['last']
                
                amount_usdt = 0
                if input_type == "비율(%)":
                    amount_usdt = usdt_balance * (input_val / 100)
                else:
                    amount_usdt = input_val
                
                qty = amount_usdt / price
                side_str = 'buy' if "LONG" in target_side else 'sell'
                
                exchange.create_market_order(target_symbol, side_str, qty)
                st.success("주문 완료!")
                time.sleep(1)
                st.rerun()
            except Exception as e:
                st.error(f"주문 실패: {e}")

except Exception as e:
    st.error(f"서버 연결 오류: {e}")
    if st.button("다시 시도"):
        st.rerun()