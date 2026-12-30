from dataclasses import dataclass
from datetime import datetime, date
from enum import Enum

@dataclass(frozen=True)
class Candle:
    timestamp: datetime
    open: float
    high: float
    low: float
    close: float
    volume: float = 0.0

@dataclass(frozen=True)
class Contract:
    security_id: str
    trading_symbol: str
    expiry: date
    strike: float
    option_type: str
    lot_size: int
    exchange_segment: str = 'NSE_FNO'

@dataclass(frozen=True)
class Signal:
    side: str
    timestamp: datetime
    reason: str

class OrderStatus(str, Enum):
    CREATED='CREATED'; SUBMITTED='SUBMITTED'; PENDING='PENDING'
    PARTIALLY_FILLED='PARTIALLY_FILLED'; FILLED='FILLED'; CANCEL_PENDING='CANCEL_PENDING'
    CANCELLED='CANCELLED'; REJECTED='REJECTED'; UNKNOWN='UNKNOWN'
