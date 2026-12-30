import argparse
from config.settings import settings
from src.niftybot.app_core import build_paper_core

def main():
    p=argparse.ArgumentParser(description='Nifty Trading Algo by Bibhuti (LIVE disabled)')
    p.add_argument('--mode',choices=['PAPER','BACKTEST','LIVE'],default=settings.mode)
    args=p.parse_args()
    if args.mode=='LIVE': raise SystemExit('LIVE mode is hard-disabled in this build.')
    settings.validate()
    if args.mode=='PAPER':
        core=build_paper_core(settings)
        print('PAPER MODE — no broker orders can be sent. Core initialized.')
        print(f"Persistent state: {settings.db_path}; kill switch: {core['risk'].state.killed}")
    else:
        print('BACKTEST mode: use scripts/run_backtest.py with verified historical datasets.')
if __name__=='__main__': main()
