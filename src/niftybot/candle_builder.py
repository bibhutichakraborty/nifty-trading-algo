from datetime import timedelta
from .models import Candle


class CandleBuilder:
    def __init__(self, minutes=5):
        if not isinstance(minutes, int) or minutes <= 0 or minutes > 1440:
            raise ValueError('Candle duration must be 1-1440 minutes')

        self.minutes = minutes
        self.interval = timedelta(minutes=minutes)
        self.current = None

    def _bucket(self, timestamp):
        midnight = timestamp.replace(
            hour=0, minute=0, second=0, microsecond=0
        )
        elapsed = timestamp.hour * 60 + timestamp.minute
        bucket = (elapsed // self.minutes) * self.minutes
        return midnight + timedelta(minutes=bucket)

    def add_tick(self, timestamp, price, volume=0):
        if price <= 0 or volume < 0:
            raise ValueError('Invalid tick price or volume')

        start = self._bucket(timestamp)

        if self.current is None:
            self.current = [start, price, price, price, price, volume]
            return None

        if start < self.current[0]:
            raise ValueError('Out-of-order tick received')

        if start != self.current[0]:
            old = self.current
            self.current = [start, price, price, price, price, volume]

            return Candle(
                old[0], old[1], old[2], old[3], old[4], old[5]
            )

        self.current[2] = max(self.current[2], price)
        self.current[3] = min(self.current[3], price)
        self.current[4] = price
        self.current[5] += volume

        return None
