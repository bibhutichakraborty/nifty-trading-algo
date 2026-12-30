from datetime import date
import pandas as pd
from src.niftybot.models import Contract
from src.niftybot.options_backtest import run_backtest


def test_entry_is_after_signal_and_never_uses_underlying_premium():
    day=date(2026,12,1)
    underlying=pd.DataFrame([
        ('2026-12-01 09:15',95,100,90,95,1),
        ('2026-12-01 09:20',95,99,91,96,1),
        ('2026-12-01 09:25',96,98,92,97,1),
        ('2026-12-01 09:30',100,103,99,102,1),
    ],columns=['timestamp','open','high','low','close','volume'])
    expiry=date(2026,12,3)
    contract=Contract('123','NIFTY-TEST-CE',expiry,100,'CE',1)
    idx=pd.to_datetime(['2026-12-01 09:30','2026-12-01 09:35','2026-12-01 09:40'])
    options=pd.DataFrame({'open':[999,10,10.5],'high':[1000,10.5,13.5],
                          'low':[998,9.5,10.2],'close':[999,10.2,13.0]},index=idx)
    out=run_backtest(underlying,{(day,expiry,100,'CE'):options},lambda *_:contract,
                     buffer=0,stop_pct=.20,target_pct=.30,slippage_bps=0,brokerage_per_order=0,
                     other_cost_rate=0)
    assert out['total_trades']==1
    trade=out['trades'].iloc[0]
    assert trade.entry_time.endswith('09:35:00')
    assert trade.entry==10
    assert trade.exit_reason=='TARGET'
