import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import streamlit as st
from config.settings import settings
from src.niftybot.app_core import build_paper_core
st.set_page_config(page_title='Nifty Trading Algo by Bibhuti',layout='wide')
st.title('Nifty Trading Algo by Bibhuti')
st.error('PAPER MODE ONLY — LIVE ORDER EXECUTION IS DISABLED')
core=build_paper_core(settings); risk=core['risk']; state=risk.state
if st.button('STOP TRADING / KILL SWITCH',type='primary'):
    risk.kill(); core['storage'].set('risk_state',state.__dict__); st.rerun()
st.metric('Starting capital',f"₹{settings.capital:,.2f}")
c1,c2,c3=st.columns(3); c1.metric('Realised P&L',f"₹{state.realised_pnl:,.2f}"); c2.metric('Trades today',state.trades); c3.metric('Remaining daily loss budget',f"₹{max(0,1500+state.realised_pnl):,.2f}")
st.write('Strategy: 5-minute NIFTY opening-range breakout')
st.write('Market feed: NOT CONNECTED' if True else 'Market feed connected')
st.write('Broker connectivity: read-only adapter not configured' if not settings.client_id else 'Credentials configured (read-only only)')
st.write('Reconciliation: NOT RUN — entries must remain blocked')
st.write('Kill switch:', 'ACTIVE' if state.killed else 'not activated')
st.caption('No live NIFTY price, expiry, contract, orders or fills are shown unless a verified feed/provider is connected.')
st.subheader('Recent paper orders')
st.json(core['storage'].orders())
