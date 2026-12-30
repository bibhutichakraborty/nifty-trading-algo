"""Run a historical NIFTY-options backtest from normalized, verified CSV exports.

underlying.csv: timestamp,open,high,low,close[,volume]
options.csv: date,expiry,strike,option_type,timestamp,open,high,low,close,lot_size,trading_symbol
All timestamps must be bar-start times in IST. No sample or synthetic market data is loaded.
"""
import argparse, os, sys
from datetime import date
import pandas as pd
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from src.niftybot.models import Contract
from src.niftybot.options_backtest import run_backtest


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--underlying',required=True); p.add_argument('--options',required=True)
    p.add_argument('--buffer',type=float,default=5.0); p.add_argument('--stop-pct',type=float,default=.20)
    p.add_argument('--target-pct',type=float,default=.30); p.add_argument('--slippage-bps',type=float,default=10)
    args=p.parse_args()
    u=pd.read_csv(args.underlying); o=pd.read_csv(args.options)
    required={'date','expiry','strike','option_type','timestamp','open','high','low','close','lot_size','trading_symbol'}
    if not required.issubset(o.columns): raise SystemExit(f'Options CSV missing columns: {sorted(required-set(o.columns))}')
    if set(o.option_type.dropna().unique())-{'CE','PE'}: raise SystemExit('option_type must be CE or PE')
    o['date']=pd.to_datetime(o.date).dt.date; o['expiry']=pd.to_datetime(o.expiry).dt.date; o['timestamp']=pd.to_datetime(o.timestamp)
    contracts={}
    for k,g in o.groupby(['date','expiry','strike','option_type']):
        r=g.iloc[0]; contracts[k]=Contract(str(r.get('security_id','CSV')),str(r.trading_symbol),r.expiry,float(r.strike),r.option_type,int(r.lot_size))
    option_data={k:g.set_index('timestamp')[['open','high','low','close']].sort_index() for k,g in o.groupby(['date','expiry','strike','option_type'])}
    # Exact historical contract mapping: only contracts present in the option dataset are eligible.
    def selector(d,spot,side):
        choices=[c for k,c in contracts.items() if k[0]==d and k[1]>=d and k[3]==side]
        if not choices: raise ValueError(f'No actual {side} contracts in dataset for {d}')
        exp=min(c.expiry for c in choices); return min((c for c in choices if c.expiry==exp),key=lambda c:abs(c.strike-spot))
    os.makedirs('reports',exist_ok=True)
    result=run_backtest(u,option_data,selector,buffer=args.buffer,stop_pct=args.stop_pct,target_pct=args.target_pct,slippage_bps=args.slippage_bps)
    print('\nBACKTEST RESULTS — supplied CSV data only')
    for k,v in result.items():
        if k not in {'trades','skips','data_note'}: print(f'{k}: {v}')
    print(f"Skipped signals: {len(result['skips'])}")
    print(result['data_note'])
    print('Reports: reports/backtest_trades.csv, reports/backtest_skipped.csv, reports/equity_curve.csv')
if __name__=='__main__': main()
