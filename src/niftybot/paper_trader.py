from .contract_selector import ContractSelector
from .models import OrderStatus


class PaperTrader:
    """Read-only Dhan quotes plus local simulated paper execution."""

    def __init__(self, adapter, contracts, broker, risk, monitor):
        self.adapter = adapter
        self.contracts = list(contracts)
        self.broker = broker
        self.risk = risk
        self.monitor = monitor

    def _deployed(self):
        return sum(
            p['avg_price'] * p['quantity']
            for p in self.broker.position.values()
        )

    def on_signal(self, signal, spot):
        selector = ContractSelector(self.contracts)
        contract = selector.select(
            spot, signal.side, signal.timestamp.date()
        )

        response = self.adapter.quote(
            contract.exchange_segment, [contract.security_id]
        )

        if response.get('status') != 'success':
            raise RuntimeError('Dhan option quote was unsuccessful')

        try:
            premium = float(
                response['data'][contract.exchange_segment]
                [contract.security_id]['last_price']
            )
        except (KeyError, TypeError, ValueError):
            raise RuntimeError('Invalid Dhan option quote response')

        approved, reason = self.risk.can_enter(
            premium=premium,
            lot_size=contract.lot_size,
            stop_pct=self.monitor.stop_loss_pct,
            deployed=self._deployed(),
        )

        if not approved:
            return {
                'status': 'RISK_REJECTED',
                'reason': reason,
                'symbol': contract.trading_symbol,
                'premium': premium,
                'estimated_lot_risk': (
                    premium * contract.lot_size
                    * self.monitor.stop_loss_pct
                ),
            }

        order = self.broker.place(
            contract.trading_symbol,
            'BUY',
            contract.lot_size,
            premium,
        )

        if order.status not in {
            OrderStatus.FILLED,
            OrderStatus.PARTIALLY_FILLED,
        }:
            return {
                'status': order.status.value,
                'symbol': contract.trading_symbol,
            }

        self.risk.state.open_positions = 1
        self.risk._save()

        return {
            'status': order.status.value,
            'symbol': contract.trading_symbol,
            'quantity': order.filled_qty,
            'entry_price': order.avg_price,
            'estimated_lot_risk': (
                order.avg_price * contract.lot_size
                * self.monitor.stop_loss_pct
            ),
        }

    def check_exits(self, option_prices):
        exits = self.monitor.check(option_prices)

        for result in exits:
            self.risk.record_trade(result['trade_pnl'])

        return exits
