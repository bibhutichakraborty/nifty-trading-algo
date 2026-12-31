import json
import sqlite3
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parent
DB = ROOT / "data" / "niftybot.sqlite3"

st.set_page_config(page_title="Nifty Trading Algo by Bibhuti", layout="wide")


@st.fragment(run_every="2s")
def dashboard():
    st.title("Nifty Trading Algo by Bibhuti")
    st.caption("PAPER ONLY | Read-only dashboard | Live broker order placement disabled")

    def read_data():
        if not DB.exists():
            return {}, []
        try:
            db = sqlite3.connect(f"file:{DB}?mode=ro", uri=True, timeout=2)
            rows = db.execute("SELECT key, value FROM kv").fetchall()
            data = {key: json.loads(value) for key, value in rows}
            orders = db.execute("SELECT internal_id, payload FROM orders").fetchall()
            db.close()
            return data, orders
        except Exception as exc:
            st.error(f"Database read error: {exc}")
            return {}, []

    data, orders = read_data()
    risk = data.get("risk_state") or {}
    position = data.get("paper_position")
    history = data.get("strategy_log", [])
    tick = data.get("last_nifty_tick") or {}
    if isinstance(history, dict):
        history = [history]
    if not isinstance(history, list):
        history = []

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
        a.metric("Latest NIFTY spot", f"₹{tick.get('price', 0):,.2f}")
        b.write("Last tick: " + str(tick.get("timestamp", "Unknown")))
    else:
        st.warning("Waiting for the runner to receive and save a valid NIFTY tick.")

    latest = history[-1] if history else {}
    st.divider()
    st.subheader("Latest Algo Decision")
    if latest:
        decision = str(latest.get("decision", "Decision pending"))
        st.markdown(f"### {decision}")
        status = latest.get("entry_status")
        if status:
            st.info(str(status))
        reason = latest.get("reason")
        if reason:
            st.write("**Reason:**", reason)
        contract_fields = [
            ("Option contract", latest.get("symbol")),
            ("Option type", latest.get("option_type")),
            ("Strike", latest.get("strike")),
            ("Expiry", latest.get("expiry")),
            ("Dhan security ID", latest.get("security_id")),
            ("NIFTY spot at signal", latest.get("spot_at_signal")),
            ("Option premium (reference)", latest.get("option_premium")),
            ("Simulated entry", latest.get("simulated_entry_price")),
            ("Target", latest.get("target_price")),
            ("Stop-loss", latest.get("stop_price")),
            ("Quantity", latest.get("quantity")),
            ("Estimated risk", latest.get("estimated_risk")),
            ("Decision time", latest.get("time")),
        ]
        visible = [(label, value) for label, value in contract_fields if value is not None]
        if visible:
            cols = st.columns(2)
            for index, (label, value) in enumerate(visible):
                cols[index % 2].write(f"**{label}:** {value}")
        if decision.startswith("SIGNAL") and not latest.get("symbol"):
            st.caption("Signal detected; contract selection/quote details will appear after the runner processes the entry.")
    else:
        st.info("No strategy decision recorded yet. Start the paper runner during market hours.")

    st.divider()
    st.subheader("Open PAPER position")
    if position:
        last_price = position.get("last_price")
        entry_price = position.get("entry_price")
        qty = position.get("quantity", 0)
        unrealised = position.get("unrealised_pnl")
        if unrealised is None and last_price is not None and entry_price is not None:
            unrealised = (last_price - entry_price) * qty - position.get("entry_fee", 0)
        a, b, c = st.columns(3)
        a.metric("Latest option premium", f"₹{last_price:,.2f}" if last_price is not None else "Waiting for quote")
        b.metric("Unrealised P&L (estimate)", f"₹{unrealised:,.2f}" if unrealised is not None else "—")
        c.metric("Quantity", str(qty))
        st.write({
            "Contract": position.get("symbol"),
            "Option type": position.get("option_type", position.get("side")),
            "Strike": position.get("strike"),
            "Expiry": position.get("expiry"),
            "Dhan security ID": position.get("security_id"),
            "NIFTY spot at signal": position.get("spot_at_signal"),
            "Option reference premium": position.get("entry_reference"),
            "Simulated entry price": entry_price,
            "Target price": position.get("target_price"),
            "Stop-loss price": position.get("stop_price"),
            "Opened at": position.get("opened_at"),
            "Last option quote time": position.get("last_price_time"),
        })
    else:
        st.info("No open PAPER position.")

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

    st.subheader("Strategy Decision History")
    st.caption("Completed 5-minute candles, contract selection, entry rejections and PAPER exits; newest first.")
    if history:
        for item in reversed(history[-100:]):
            title = f"{item.get('time', 'Unknown time')} | {item.get('decision', 'Decision')}"
            with st.expander(title):
                if item.get("reason"):
                    st.write("**Reason:**", item.get("reason"))
                st.json({key: value for key, value in item.items() if key not in ("time", "decision", "reason")})
    else:
        st.info("No completed strategy candles recorded yet. Start the paper runner during market hours.")

    st.subheader("Saved orders")
    if orders:
        for oid, payload in orders[-20:]:
            with st.expander(str(oid)):
                st.json(json.loads(payload))
    else:
        st.info("No saved orders.")

    st.caption("All entries, fills, targets, stops and P&L shown here are PAPER simulations/reference estimates. This dashboard is read-only and cannot place or modify broker orders.")
    st.caption("Auto-refresh: every 2 seconds")


dashboard()
