from config.settings import Settings
from src.niftybot.app_core import build_paper_core
from src.niftybot.paper_broker import PaperBroker
from src.niftybot.position_monitor import PositionMonitor
from src.niftybot.models import OrderStatus


def test_stop_loss_closes_position():
    broker = PaperBroker(starting_capital=100000)
    broker.place('NIFTY_CE', 'BUY', 1, 100)

    monitor = PositionMonitor(broker, 0.20, 0.30)
    exits = monitor.check({'NIFTY_CE': 79})

    assert len(exits) == 1
    assert exits[0]['reason'] == 'STOP_LOSS'
    assert 'NIFTY_CE' not in broker.position


def test_target_closes_position():
    broker = PaperBroker(starting_capital=100000)
    broker.place('NIFTY_CE', 'BUY', 1, 100)

    monitor = PositionMonitor(broker, 0.20, 0.30)
    exits = monitor.check({'NIFTY_CE': 131})

    assert len(exits) == 1
    assert exits[0]['reason'] == 'TARGET'
    assert 'NIFTY_CE' not in broker.position


def test_monitor_ignores_prices_between_thresholds():
    broker = PaperBroker(starting_capital=100000)
    broker.place('NIFTY_CE', 'BUY', 1, 100)

    monitor = PositionMonitor(broker, 0.20, 0.30)
    assert monitor.check({'NIFTY_CE': 110}) == []
    assert 'NIFTY_CE' in broker.position


def test_insufficient_cash_rejects_order():
    broker = PaperBroker(starting_capital=1000)
    order = broker.place('NIFTY_CE', 'BUY', 20, 100)

    assert order.status == OrderStatus.REJECTED
    assert broker.cash == 1000
    assert broker.position == {}


def test_core_monitor_uses_same_paper_broker(tmp_path):
    settings = Settings(db_path=str(tmp_path / 'paper.sqlite'))
    core = build_paper_core(settings)

    assert core['position_monitor'].broker is core['paper']
    assert core['risk'].max_trades == 3
    assert core['risk'].risk == 500
    assert core['risk'].max_deploy == 0.70
