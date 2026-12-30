from datetime import datetime,date
import pytest
from src.niftybot.models import Candle,Contract,OrderStatus
from src.niftybot.breakout_strategy import OpeningRangeBreakout
from src.niftybot.contract_selector import ContractSelector,ContractSelectionError
from src.niftybot.risk_manager import RiskManager,RiskState
from src.niftybot.paper_broker import PaperBroker
from src.niftybot.storage import Storage
from src.niftybot.order_manager import OrderManager
from src.niftybot.reconciliation import Reconciliation

def c(day,hour,minute,o,h,l,cl): return Candle(datetime(2026,1,5,hour,minute),o,h,l,cl)
def test_opening_range_and_bullish_signal():
    s=OpeningRangeBreakout(2)
    for x in [c(5,9,15,100,105,99,103),c(5,9,20,103,106,101,104),c(5,9,25,104,107,102,106)]: assert s.on_candle(x) is None
    sig=s.on_candle(c(5,9,30,106,112,106,110)); assert sig.side=='CE'
    assert s.on_candle(c(5,9,30,106,112,106,110)) is None

def test_bearish_signal():
    s=OpeningRangeBreakout()
    for x in [c(5,9,15,100,105,99,103),c(5,9,20,103,106,101,104),c(5,9,25,104,107,102,106)]: s.on_candle(x)
    assert s.on_candle(c(5,9,30,103,104,90,95)).side=='PE'

def test_contract_selection_nearest_and_expiry():
    cs=[Contract('1','NIFTY1',date(2026,1,8),25000,'CE',75),Contract('2','NIFTY2',date(2026,1,8),25100,'PE',75),Contract('3','OLD',date(2026,1,1),25000,'CE',75)]
    assert ContractSelector(cs).select(25040,'CE',date(2026,1,5)).security_id=='1'
    with pytest.raises(ContractSelectionError): ContractSelector([]).select(1,'CE',date.today())

def test_risk_sizing_limits():
    r=RiskManager(RiskState('2026-01-01'),risk_per_trade=500)
    assert r.can_enter(100,25,.2)[0] is True
    assert r.can_enter(200,75,.2)[0] is False
    r.state.trades=2; assert not r.can_enter(100,1,.2)[0]
    r.kill(); assert not r.can_enter(10,1,.2)[0]

def test_paper_partial_and_reject():
    b=PaperBroker(); o=b.place('NIFTY','BUY',10,100,fill_fraction=.5); assert o.status==OrderStatus.PARTIALLY_FILLED and o.filled_qty==5
    assert b.place('NIFTY','BUY',1,100,reject=True).status==OrderStatus.REJECTED

def test_order_state_and_duplicate_callback(tmp_path):
    om=OrderManager(Storage(str(tmp_path/'db.sqlite'))); oid=om.create({'symbol':'X'})
    om.transition(oid,'SUBMITTED','B1'); om.transition(oid,'FILLED')
    assert om.apply_callback(oid,'FILLED')['status']=='FILLED'
    with pytest.raises(ValueError): om.transition(oid,'PENDING')

def test_reconciliation_blocks_mismatch():
    r=Reconciliation().compare_readonly([],[],[{'x':1}],[]); assert not r['ok'] and r['entries_blocked']
