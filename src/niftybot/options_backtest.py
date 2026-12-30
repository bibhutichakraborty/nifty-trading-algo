"""Strict, no-lookahead historical options backtester.

Input option_data maps (session_date, expiry, strike, option_type) to a DataFrame
indexed by timezone-aware/naive IST bar-start timestamps with OHLC columns.
A signal confirmed at an underlying candle close enters at the FIRST option bar
whose timestamp is strictly later than that close. Missing bars are skipped.
"""
from __future__ import annotations
import pandas as pd
from .breakout_strategy import OpeningRangeBreakout
from .models import Candle

REQUIRED = {"timestamp", "open", "high", "low", "close"}


def _charges(entry_value: float, exit_value: float, brokerage_per_order: float,
             exchange_txn_rate: float = 0.00053, sebi_rate: float = 0.000001,
             gst_rate: float = 0.18, stt_sell_rate: float = 0.001):
    """Transparent approximate NSE options charges; update rates before reliance.
    STT is applied to sell premium turnover; GST to brokerage + exchange txn + SEBI.
    Stamp duty and other levies are included as configurable conservative estimate
    in the CLI's `other_cost_rate` rather than silently assumed to be zero.
    """
    turnover = entry_value + exit_value
    brokerage = 2 * brokerage_per_order
    exchange = turnover * exchange_txn_rate
    sebi = turnover * sebi_rate
    gst = (brokerage + exchange + sebi) * gst_rate
    stt = exit_value * stt_sell_rate
    return brokerage + exchange + sebi + gst + stt


def run_backtest(underlying: pd.DataFrame, option_data: dict, selector,
                 capital=100000, risk_per_trade=500, daily_loss_limit=1500,
                 max_trades_per_day=2, max_deploy=.70, buffer=0.0,
                 stop_pct=.20, target_pct=.30, slippage_bps=10,
                 brokerage_per_order=20, other_cost_rate=0.00003):
    if not REQUIRED.issubset(underlying.columns):
        raise ValueError(f"Underlying missing {REQUIRED-set(underlying.columns)}")
    if not 0 < stop_pct < 1 or target_pct <= 0 or slippage_bps < 0:
        raise ValueError("Invalid stop/target/slippage configuration")
    u = underlying.copy()
    u["timestamp"] = pd.to_datetime(u.timestamp)
    u = u.sort_values("timestamp").reset_index(drop=True)
    trades, skips = [], []
    strat = None; current_day = None; day_pnl = 0.0; day_trades = 0; busy_until = None
    for row in u.itertuples(index=False):
        ts = pd.Timestamp(row.timestamp)
        if current_day != ts.date():
            current_day = ts.date(); day_pnl = 0.0; day_trades = 0; busy_until = None
            strat = OpeningRangeBreakout(buffer=buffer)
        sig = strat.on_candle(Candle(ts.to_pydatetime(), float(row.open), float(row.high),
                                    float(row.low), float(row.close), float(getattr(row,"volume",0))))
        if not sig: continue
        if busy_until is not None and ts <= busy_until:
            skips.append({"timestamp": ts.isoformat(), "reason": "one-position-at-a-time gate"}); continue
        if day_trades >= max_trades_per_day:
            skips.append({"timestamp": ts.isoformat(), "reason": "daily trade cap"}); continue
        if day_pnl <= -daily_loss_limit:
            skips.append({"timestamp": ts.isoformat(), "reason": "daily loss limit"}); continue
        try:
            contract = selector(ts.date(), float(row.close), sig.side)
        except Exception as exc:
            skips.append({"timestamp": ts.isoformat(), "reason": f"contract selection failed: {type(exc).__name__}: {exc}"}); continue
        key = (ts.date(), contract.expiry, contract.strike, contract.option_type)
        bars = option_data.get(key)
        if bars is None or bars.empty:
            skips.append({"timestamp": ts.isoformat(), "reason": "missing option contract data", "contract": getattr(contract,"trading_symbol","")}); continue
        bars = bars.copy(); bars.index = pd.to_datetime(bars.index); bars = bars.sort_index()
        # Crucial: strict greater-than excludes the option bar concurrent with signal close.
        future = bars[bars.index > ts]
        if future.empty:
            skips.append({"timestamp": ts.isoformat(), "reason": "no next option candle"}); continue
        entry_ts, entry_bar = next(future.iterrows())
        if pd.isna(entry_bar.open) or float(entry_bar.open) <= 0:
            skips.append({"timestamp": ts.isoformat(), "reason": "invalid option entry OHLC"}); continue
        raw_entry = float(entry_bar.open)
        entry = raw_entry * (1 + slippage_bps/10000)
        qty = int(contract.lot_size)
        stop, target = entry*(1-stop_pct), entry*(1+target_pct)
        deploy = entry*qty
        risk = (entry-stop)*qty
        if risk > risk_per_trade or deploy > capital*max_deploy:
            skips.append({"timestamp":ts.isoformat(),"reason":"risk/deployment gate","risk":risk,"deployment":deploy}); continue
        exit_price = None; exit_ts = None; reason = None
        # Start AFTER entry bar. Conservatively assume stop is hit first if both levels trade.
        for ots, b in future[future.index > entry_ts].iterrows():
            lo, hi = float(b.low), float(b.high)
            if lo <= stop:
                exit_price=stop; exit_ts=ots; reason="STOP"; break
            if hi >= target:
                exit_price=target; exit_ts=ots; reason="TARGET"; break
            if ots.time() >= pd.Timestamp("15:15").time():
                exit_price=float(b.close); exit_ts=ots; reason="TIME_EXIT"; break
        if exit_price is None:
            # No future bar to confirm an exit: do not fabricate a close.
            skips.append({"timestamp":ts.isoformat(),"reason":"no exit candle before dataset end"}); continue
        exit_price *= 1 - slippage_bps/10000
        gross=(exit_price-entry)*qty
        entry_value=entry*qty; exit_value=exit_price*qty
        costs=_charges(entry_value,exit_value,brokerage_per_order) + (entry_value+exit_value)*other_cost_rate
        net=gross-costs
        day_pnl += net; day_trades += 1; busy_until = exit_ts
        trades.append({"date":str(ts.date()),"signal_time":ts.isoformat(),"entry_time":entry_ts.isoformat(),
            "exit_time":exit_ts.isoformat(),"symbol":contract.trading_symbol,"expiry":str(contract.expiry),
            "strike":contract.strike,"option_type":contract.option_type,"qty":qty,"entry":entry,
            "exit":exit_price,"gross_pnl":gross,"charges_estimate":costs,"net_pnl":net,"exit_reason":reason})
    df=pd.DataFrame(trades)
    if not df.empty: df.to_csv("reports/backtest_trades.csv",index=False)
    if not df.empty:
        equity=df.net_pnl.cumsum()+capital
        peak=equity.cummax(); dd=equity-peak
        wins=df[df.net_pnl>0]; losses=df[df.net_pnl<0]
        gross_profit=float(wins.net_pnl.sum()); gross_loss=abs(float(losses.net_pnl.sum()))
        monthly=df.assign(month=pd.to_datetime(df.date).dt.to_period("M").astype(str)).groupby("month").net_pnl.sum().to_dict()
        max_consecutive=run=0
        for p in df.net_pnl:
            run=run+1 if p<0 else 0; max_consecutive=max(max_consecutive,run)
        metrics={"total_trades":len(df),"wins":len(wins),"losses":len(losses),
            "win_rate_pct":100*len(wins)/len(df),"gross_pnl":float(df.gross_pnl.sum()),
            "net_pnl":float(df.net_pnl.sum()),"average_trade":float(df.net_pnl.mean()),
            "max_drawdown":float(dd.min()),"profit_factor":gross_profit/gross_loss if gross_loss else None,
            "largest_loss":float(df.net_pnl.min()),"max_consecutive_losses":max_consecutive,
            "monthly_performance":monthly}
        pd.DataFrame({"equity":equity.values,"date":df.date.values}).to_csv("reports/equity_curve.csv",index=False)
    else:
        metrics={"total_trades":0,"wins":0,"losses":0,"win_rate_pct":0.0,"gross_pnl":0.0,
            "net_pnl":0.0,"average_trade":0.0,"max_drawdown":0.0,"profit_factor":None,
            "largest_loss":0.0,"max_consecutive_losses":0,"monthly_performance":{}}
    pd.DataFrame(skips).to_csv("reports/backtest_skipped.csv",index=False)
    return {**metrics,"trades":df,"skips":pd.DataFrame(skips),
            "data_note":"Only supplied real option OHLC is used; entries occur on the next option bar. Missing bars are skipped. Charges are estimates, not broker contract-note values."}
