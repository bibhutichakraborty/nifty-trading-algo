import io
import pandas as pd
import requests
from .models import Contract

# Official Dhan instrument master URL; column names are validated before parsing.
INSTRUMENT_URL='https://images.dhan.co/api-data/api-scrip-master.csv'
class InstrumentMaster:
    REQUIRED={'SEM_EXM_EXCH_ID','SEM_SEGMENT','SEM_SMST_SECURITY_ID','SEM_TRADING_SYMBOL','SEM_EXPIRY_DATE','SEM_STRIKE_PRICE','SEM_OPTION_TYPE','SEM_LOT_UNITS'}
    def __init__(self, url=INSTRUMENT_URL, session=None): self.url=url; self.session=session or requests.Session()
    def fetch(self):
        r=self.session.get(self.url, timeout=30); r.raise_for_status()
        df=pd.read_csv(io.BytesIO(r.content), low_memory=False)
        missing=self.REQUIRED-set(df.columns)
        if missing: raise ValueError(f'Instrument master schema changed; missing {sorted(missing)}')
        rows=[]
        f=df[(df.SEM_EXM_EXCH_ID=='NSE') & (df.SEM_SEGMENT=='D') & (df.SEM_OPTION_TYPE.isin(['CE','PE']))]
        # Restrict to NIFTY contracts; require an identifying master field rather than guessing from IDs.
        if 'SEM_CUSTOM_SYMBOL' in f.columns:
            f=f[f.SEM_CUSTOM_SYMBOL.astype(str).str.upper().str.contains('NIFTY', na=False)]
        elif 'SEM_INSTRUMENT_NAME' in f.columns:
            f=f[f.SEM_INSTRUMENT_NAME.astype(str).str.upper().eq('OPTIDX')]
            f=f[f.SEM_TRADING_SYMBOL.astype(str).str.upper().str.startswith('NIFTY')]
        else:
            raise ValueError('Instrument master lacks a NIFTY-identifying column; refusing ambiguous contracts')
        for x in f.itertuples():
            try:
                expiry=pd.to_datetime(x.SEM_EXPIRY_DATE, dayfirst=False, errors='raise').date()
                rows.append(Contract(str(x.SEM_SMST_SECURITY_ID),str(x.SEM_TRADING_SYMBOL),expiry,float(x.SEM_STRIKE_PRICE),str(x.SEM_OPTION_TYPE),int(x.SEM_LOT_UNITS)))
            except (ValueError, TypeError): continue
        if not rows: raise ValueError('No NIFTY option rows parsed; refusing stale/incompatible master')
        return rows
