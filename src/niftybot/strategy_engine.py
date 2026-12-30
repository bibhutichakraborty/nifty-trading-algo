from .candle_builder import CandleBuilder
from .breakout_strategy import OpeningRangeBreakout


class StrategyEngine:
    """Converts underlying ticks into completed candles and breakout signals."""

    def __init__(self, buffer=0.0, candle_minutes=5):
        self.candles = CandleBuilder(candle_minutes)
        self.strategy = OpeningRangeBreakout(buffer)
        self.last_candle = None
        self.last_signal = None

    def on_tick(self, timestamp, price, volume=0):
        candle = self.candles.add_tick(timestamp, price, volume)

        if candle is None:
            return None

        self.last_candle = candle
        signal = self.strategy.on_candle(candle)

        if signal is not None:
            self.last_signal = signal

        return signal
