from uuid import uuid4
from .models import OrderStatus
_ALLOWED={OrderStatus.CREATED:{OrderStatus.SUBMITTED,OrderStatus.REJECTED},OrderStatus.SUBMITTED:{OrderStatus.PENDING,OrderStatus.PARTIALLY_FILLED,OrderStatus.FILLED,OrderStatus.REJECTED,OrderStatus.UNKNOWN},OrderStatus.PENDING:{OrderStatus.PARTIALLY_FILLED,OrderStatus.FILLED,OrderStatus.CANCEL_PENDING,OrderStatus.REJECTED,OrderStatus.UNKNOWN},OrderStatus.PARTIALLY_FILLED:{OrderStatus.PARTIALLY_FILLED,OrderStatus.FILLED,OrderStatus.CANCEL_PENDING,OrderStatus.UNKNOWN},OrderStatus.CANCEL_PENDING:{OrderStatus.CANCELLED,OrderStatus.FILLED,OrderStatus.UNKNOWN}}
class OrderManager:
    def __init__(self,storage): self.storage=storage
    def create(self,payload):
        oid=str(uuid4()); self.storage.save_order(oid,dict(payload,status=OrderStatus.CREATED.value,broker_order_id=None)); return oid
    def transition(self,oid,new_status,broker_order_id=None):
        rows=dict(self.storage.orders()); p=rows[oid]; old=OrderStatus(p['status']); new=OrderStatus(new_status)
        if new not in _ALLOWED.get(old,set()): raise ValueError(f'Illegal order transition {old}->{new}')
        p['status']=new.value
        if broker_order_id: p['broker_order_id']=broker_order_id
        self.storage.save_order(oid,p); return p
    def apply_callback(self,oid,new_status,broker_order_id=None):
        p=dict(self.storage.orders())[oid]
        if p['status']==new_status: return p
        return self.transition(oid,new_status,broker_order_id)
