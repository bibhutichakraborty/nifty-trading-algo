from datetime import datetime

import pytest

from src.niftybot.candle_builder import CandleBuilder
from src.niftybot.strategy_engine import StrategyEngine


def test_five_minute_candle():
    b = CandleBuilder(5)

    assert b.add_tick(datetime(2026, 1, 5, 9, 15), 100) is None
    assert b.add_tick(datetime(2026, 1, 5, 9, 19), 105) is None

    candle = b.add_tick(datetime(2026, 1, 5, 9, 20), 103)

    assert candle.open == 100
    assert candle.high == 105
    assert candle.low == 100
    assert candle.close == 105


def test_custom_timeframe():
    b = CandleBuilder(15)

    b.add_tick(datetime(2026, 1, 5, 9, 15), 100)
    candle = b.add_tick(datetime(2026, 1, 5, 9, 30), 110)

    assert candle.timestamp == datetime(2026, 1, 5, 9, 15)
    assert candle.close == 100


def test_out_of_order_tick_rejected():
    b = CandleBuilder(5)
    b.add_tick(datetime(2026, 1, 5, 9, 20), 100)

    with pytest.raises(ValueError):
        b.add_tick(datetime(2026, 1, 5, 9, 15), 99)


def test_strategy_engine_builds_candles():
    engine = StrategyEngine()

    assert engine.on_tick(datetime(2026, 1, 5, 9, 15), 100) is None
    assert engine.on_tick(datetime(2026, 1, 5, 9, 20), 105) is None

    assert engine.last_candle is not None
    assert engine.last_candle.open == 100
    assert engine.last_candle.close == 100
