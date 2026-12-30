from dataclasses import dataclass
@dataclass
class DhanCredentials:
    client_id: str
    access_token: str
    def headers(self):
        if not self.client_id or not self.access_token: raise RuntimeError('Dhan credentials not configured')
        return {'access-token':self.access_token,'client-id':self.client_id,'Content-Type':'application/json'}
