from datetime import time
from .models import Signal

class OpeningRangeBreakout:
    def __init__(self, buffer=0.0, require_body_confirmation=True):
        self.buffer = float(buffer)
        self.require_body_confirmation = require_body_confirmation
        self._day = None; self._opening = []; self.high = None; self.low = None
        self._signalled = set()

    def on_candle(self, candle):
        d = candle.timestamp.date()
        if d != self._day:
            self._day=d; self._opening=[]; self.high=None; self.low=None; self._signalled=set()
        t=candle.timestamp.time()
        if time(9,15) <= t < time(9,30):
            if len(self._opening) < 3: self._opening.append(candle)
            if len(self._opening)==3:
                self.high=max(x.high for x in self._opening); self.low=min(x.low for x in self._opening)
            return None
        if self.high is None or t >= time(15,15): return None
        key=candle.timestamp
        if key in self._signalled: return None
        bullish = candle.close > self.high+self.buffer and (not self.require_body_confirmation or candle.close>candle.open)
        bearish = candle.close < self.low-self.buffer and (not self.require_body_confirmation or candle.close<candle.open)
        if bullish or bearish:
            self._signalled.add(key)
            return Signal('CE' if bullish else 'PE', candle.timestamp, 'OR high breakout' if bullish else 'OR low breakdown')
        return None
