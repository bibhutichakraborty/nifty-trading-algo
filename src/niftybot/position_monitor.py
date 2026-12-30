class PositionMonitor:
    def __init__(self, broker, stop_loss_pct=0.20, target_pct=0.30):
        if not 0 < stop_loss_pct < 1 or target_pct <= 0:
            raise ValueError('Invalid exit percentages')
        self.broker = broker
        self.stop_loss_pct = stop_loss_pct
        self.target_pct = target_pct

    def check(self, prices):
        exits = []

        for symbol, position in list(self.broker.position.items()):
            price = prices.get(symbol)
            if price is None or price <= 0:
                continue

            entry = position['avg_price']
            stop = entry * (1 - self.stop_loss_pct)
            target = entry * (1 + self.target_pct)

            reason = (
                'STOP_LOSS' if price <= stop
                else 'TARGET' if price >= target
                else None
            )
            if reason is None:
                continue

            before = self.broker.realised
            order = self.broker.place(
                symbol, 'SELL', position['quantity'], price
            )

            if order.status.value == 'FILLED':
                exits.append({
                    'symbol': symbol,
                    'reason': reason,
                    'entry_price': entry,
                    'exit_price': order.avg_price,
                    'quantity': order.filled_qty,
                    'trade_pnl': self.broker.realised - before,
                })

        return exits
