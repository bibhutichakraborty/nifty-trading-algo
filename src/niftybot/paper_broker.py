from dataclasses import dataclass
from uuid import uuid4
from .models import OrderStatus


@dataclass
class PaperOrder:
    internal_id: str
    symbol: str
    side: str
    quantity: int
    status: OrderStatus
    filled_qty: int = 0
    avg_price: float = 0.0


class PaperBroker:
    def __init__(
        self,
        slippage_bps=5,
        brokerage_per_order=20,
        starting_capital=100000,
    ):
        self.orders = {}
        self.slippage = slippage_bps / 10000
        self.brokerage = brokerage_per_order
        self.starting_capital = float(starting_capital)
        self.cash = float(starting_capital)
        self.realised = 0.0
        self.position = {}
        self.fees_paid = 0.0

    def equity(self, prices=None):
        prices = prices or {}
        unrealised = 0.0

        for symbol, pos in self.position.items():
            mark = float(prices.get(symbol, pos['avg_price']))
            unrealised += (
                mark - pos['avg_price']
            ) * pos['quantity']

        return self.cash + sum(
            p['quantity'] * p['avg_price']
            for p in self.position.values()
        ) + unrealised

    def place(
        self,
        symbol,
        side,
        qty,
        reference_price,
        fill_fraction=1.0,
        reject=False,
    ):
        if side not in {'BUY', 'SELL'}:
            raise ValueError('Invalid order side')
        if qty <= 0 or reference_price <= 0:
            raise ValueError('Invalid quantity or price')
        if not 0 <= fill_fraction <= 1:
            raise ValueError('Invalid fill fraction')

        oid = str(uuid4())
        order = PaperOrder(
            oid, symbol, side, qty, OrderStatus.CREATED
        )
        self.orders[oid] = order

        if reject:
            order.status = OrderStatus.REJECTED
            return order

        fill_price = reference_price * (
            1 + self.slippage if side == 'BUY'
            else 1 - self.slippage
        )

        filled = int(qty * fill_fraction)

        if filled == 0:
            order.status = OrderStatus.PENDING
            return order

        notional = filled * fill_price
        fee = self.brokerage

        if side == 'BUY':
            required = notional + fee
            if required > self.cash:
                order.status = OrderStatus.REJECTED
                return order

            pos = self.position.get(symbol)
            if pos:
                total_qty = pos['quantity'] + filled
                pos['avg_price'] = (
                    pos['avg_price'] * pos['quantity']
                    + fill_price * filled
                ) / total_qty
                pos['quantity'] = total_qty
            else:
                self.position[symbol] = {
                    'quantity': filled,
                    'avg_price': fill_price,
                }

            self.cash -= required

        else:
            pos = self.position.get(symbol)
            if not pos or pos['quantity'] < filled:
                order.status = OrderStatus.REJECTED
                return order

            pnl = (
                fill_price - pos['avg_price']
            ) * filled

            self.realised += pnl - fee
            self.cash += notional - fee
            pos['quantity'] -= filled

            if pos['quantity'] == 0:
                del self.position[symbol]

        self.fees_paid += fee
        order.filled_qty = filled
        order.avg_price = fill_price
        order.status = (
            OrderStatus.FILLED if filled == qty
            else OrderStatus.PARTIALLY_FILLED
        )
        return order

    def cancel(self, oid):
        order = self.orders[oid]
        if order.status in {
            OrderStatus.FILLED,
            OrderStatus.REJECTED,
        }:
            return order

        order.status = OrderStatus.CANCELLED
        return order
