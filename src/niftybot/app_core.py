from datetime import datetime
from zoneinfo import ZoneInfo

from .storage import Storage
from .risk_manager import RiskManager, RiskState
from .paper_broker import PaperBroker
from .order_manager import OrderManager
from .position_monitor import PositionMonitor
from .monitoring import configure_logging

IST = ZoneInfo('Asia/Kolkata')

def build_paper_core(settings):
    settings.validate()
    storage = Storage(settings.db_path)
    today = datetime.now(IST).date().isoformat()

    raw = storage.get('risk_state')
    if raw and raw.get('trading_date') == today:
        state = RiskState(**raw)
    else:
        state = RiskState(today)
        storage.set('risk_state', state.__dict__)

    risk = RiskManager(
        state,
        capital=settings.capital,
        risk_per_trade=settings.risk_per_trade,
        daily_loss=settings.daily_loss_limit,
        max_trades=settings.max_trades_per_day,
        max_deploy=settings.max_deployment_pct,
        persist=lambda value: storage.set('risk_state', value),
    )

    paper = PaperBroker(starting_capital=settings.capital)
    position_monitor = PositionMonitor(
        paper, settings.stop_loss_pct, settings.target_pct
    )

    return {
        'storage': storage,
        'risk': risk,
        'paper': paper,
        'position_monitor': position_monitor,
        'orders': OrderManager(storage),
        'logger': configure_logging(),
    }
