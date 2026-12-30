"""Pre-session checks. Never submits broker orders."""
import os, sys
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from config.settings import settings
from src.niftybot.instrument_master import InstrumentMaster


def main():
    print('NIFTY DHAN ALGO V2 — PRE-FLIGHT (READ-ONLY / PAPER ONLY)')
    print('IST:', datetime.now(ZoneInfo('Asia/Kolkata')).isoformat())
    checks=[]
    checks.append(('Mode is PAPER', settings.mode.upper()=='PAPER'))
    checks.append(('Client ID configured', bool(settings.client_id)))
    checks.append(('Access token configured', bool(settings.access_token)))
    checks.append(('Data API credentials present', bool(settings.client_id and settings.access_token)))
    try:
        rows=InstrumentMaster().fetch(); checks.append((f'Instrument master downloaded ({len(rows)} option rows)',True))
    except Exception as e:
        checks.append((f'Instrument master download: {type(e).__name__}: {e}',False))
    for name,ok in checks: print(('PASS' if ok else 'FAIL')+' — '+name)
    print('\nNo order permissions are used. This check does not validate Data API entitlement, market feed, account-specific expiry availability, or exchange holiday status.')
    return 0 if all(ok for _,ok in checks) else 2
if __name__=='__main__': raise SystemExit(main())
