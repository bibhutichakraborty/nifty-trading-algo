from datetime import date, datetime
from types import SimpleNamespace

from src.niftybot.models import Contract, Signal
from src.niftybot.paper_broker import PaperBroker
from src.niftybot.position_monitor import PositionMonitor
from src.niftybot.paper_trader import PaperTrader
from src.niftybot.risk_manager import RiskManager, RiskState


class FakeAdapter:
    def __init__(self, premium):
        self.premium = premium

    def quote(self, segment, ids):
        return {
            'status': 'success',
            'data': {
                segment: {
                    ids[0]: {'last_price': self.premium}
                }
            },
        }


def make_trader(premium):
    contract = Contract(
        '123', 'NIFTY-TEST-CE', date(2027, 1, 7),
        25000, 'CE', 65
    )
    broker = PaperBroker(starting_capital=100000)
    risk = RiskManager(
        RiskState('2026-12-30'),
        risk_per_trade=500,
        max_trades=3,
        max_deploy=.70,
    )
    monitor = PositionMonitor(broker, .20, .30)
    trader = PaperTrader(
        FakeAdapter(premium), [contract], broker, risk, monitor
    )
    signal = Signal('CE', datetime(2026, 12, 30, 10, 0), 'test')
    return trader, signal, broker, risk


def test_excessive_option_premium_rejected():
    trader, signal, broker, risk = make_trader(182.8)
    result = trader.on_signal(signal, 25250)

    assert result['status'] == 'RISK_REJECTED'
    assert result['estimated_lot_risk'] > 500
    assert broker.position == {}
    assert risk.state.open_positions == 0


def test_valid_premium_creates_paper_position():
    trader, signal, broker, risk = make_trader(30)
    result = trader.on_signal(signal, 25250)

    assert result['status'] == 'FILLED'
    assert result['quantity'] == 65
    assert 'NIFTY-TEST-CE' in broker.position
    assert risk.state.open_positions == 1


def test_target_exit_updates_daily_risk_state():
    trader, signal, broker, risk = make_trader(30)
    trader.on_signal(signal, 25250)

    exits = trader.check_exits({'NIFTY-TEST-CE': 40})

    assert len(exits) == 1
    assert exits[0]['reason'] == 'TARGET'
    assert risk.state.trades == 1
    assert risk.state.open_positions == 0


def test_risk_rejection_does_not_consume_trade():
    trader, signal, broker, risk = make_trader(182.8)
    trader.on_signal(signal, 25250)

    assert risk.state.trades == 0
    assert risk.state.open_positions == 0
