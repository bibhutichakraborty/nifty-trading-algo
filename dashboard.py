
import json
import sqlite3
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parent
DB = ROOT / "data" / "niftybot.sqlite3"

st.set_page_config(page_title="NIFTY Paper Trading", layout="wide")

@st.fragment(run_every="2s")
def dashboard():
    st.title("Nifty Trading Algo by Bibhuti — Paper Trading Dashboard")
    st.caption("PAPER ONLY | Live broker order placement disabled")

    def read_data():
        if not DB.exists():
            return {}, []
        try:
            db = sqlite3.connect(f"file:{DB}?mode=ro", uri=True, timeout=2)
            rows = db.execute("SELECT key, value FROM kv").fetchall()
            data = {k: json.loads(v) for k, v in rows}
            orders = db.execute("SELECT internal_id, payload FROM orders").fetchall()
            db.close()
            return data, orders
        except Exception as exc:
            st.error(f"Database read error: {exc}")
            return {}, []

    data, orders = read_data()
    risk = data.get("risk_state") or {}
    position = data.get("paper_position")
    decision_log = data.get("strategy_log", [])
    tick = data.get("last_nifty_tick") or {}

    capital = 100000
    pnl = risk.get("realised_pnl", 0)
    trades = risk.get("trades_today", risk.get("trades", 0))
    open_positions = risk.get("open_positions", 0)

    a, b, c, d = st.columns(4)
    a.metric("Starting capital", f"₹{capital:,.0f}")
    b.metric("Realised P&L", f"₹{pnl:,.2f}")
    c.metric("Trades today", str(trades))
    d.metric("Open positions", str(open_positions))

    st.divider()
    st.subheader("NIFTY live feed")

    if tick:
        a, b = st.columns(2)
        a.metric("Latest NIFTY price", f"₹{tick.get('price', 0):,.2f}")
        b.write("Last tick: " + str(tick.get("timestamp", "Unknown")))
    else:
        st.warning("Waiting for the runner to receive and save a valid NIFTY tick.")

    st.subheader("Paper position")
    if position:
        st.json(position)
    else:
        st.info("No open paper position.")

    st.subheader("Risk controls")
    st.write({
        "Daily loss limit": "₹1,500",
        "Risk per trade": "₹500",
        "Maximum trades/day": 3,
        "Maximum deployment": "70%",
        "Stop loss": "20%",
        "Target": "30%",
        "Kill switch": risk.get("killed", "Unknown"),
    })

    st.subheader("Strategy Decision Log")
    st.caption("Completed 5-minute candles and actual strategy decisions; newest first.")

    if decision_log:
        for item in reversed(decision_log[-100:]):
            title = (
                str(item.get("time", "Unknown time")) + " | "
                + str(item.get("decision", "Decision"))
            )
            with st.expander(title):
                st.write("Reason:", item.get("reason", "Not recorded"))
                fields = {
                    key: value for key, value in item.items()
                    if key not in ("time", "decision", "reason")
                }
                if fields:
                    st.json(fields)
    else:
        st.info("No completed strategy candles recorded yet. Start the paper runner.")

    st.subheader("Saved orders")
    if orders:
        for oid, payload in orders[-20:]:
            with st.expander(str(oid)):
                st.json(json.loads(payload))
    else:
        st.info("No saved orders.")

    st.caption("Dashboard data is read-only. It cannot place or modify broker orders.")
    st.caption("Auto-refresh: every 2 seconds")

dashboard()
