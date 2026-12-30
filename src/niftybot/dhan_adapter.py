import logging, requests
from .authentication import DhanCredentials
log=logging.getLogger(__name__)
BASE='https://api.dhan.co/v2'
class DhanReadOnlyAdapter:
    """Read-only REST adapter. Deliberately has no order-placement method."""
    def __init__(self, credentials: DhanCredentials, session=None): self.credentials=credentials; self.session=session or requests.Session()
    def _post(self,path,payload):
        r=self.session.post(BASE+path,headers=self.credentials.headers(),json=payload,timeout=15)
        if r.status_code==429: raise RuntimeError('Dhan API throttled (429); back off')
        r.raise_for_status()
        try: return r.json()
        except ValueError as e: raise RuntimeError('Malformed Dhan JSON response') from e
    def quote(self, segment, security_ids): return self._post('/marketfeed/ltp',{segment:[int(x) for x in security_ids]})
    def ohlc(self, segment, security_ids): return self._post('/marketfeed/ohlc',{segment:[int(x) for x in security_ids]})
    def order_book(self):
        r=self.session.get(BASE+'/orders',headers=self.credentials.headers(),timeout=15); r.raise_for_status(); return r.json()
    def trade_book(self):
        r=self.session.get(BASE+'/trades',headers=self.credentials.headers(),timeout=15); r.raise_for_status(); return r.json()
    def positions(self):
        r=self.session.get(BASE+'/positions',headers=self.credentials.headers(),timeout=15); r.raise_for_status(); return r.json()
    def health(self): return {'configured':bool(self.credentials.client_id and self.credentials.access_token),'read_only':True}
