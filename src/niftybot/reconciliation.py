class Reconciliation:
    def compare_readonly(self,local_orders,broker_orders,local_positions,broker_positions):
        issues=[]
        if local_positions!=broker_positions: issues.append('position mismatch/orphan position')
        local_ids={x.get('broker_order_id') for x in local_orders if x.get('broker_order_id')}
        broker_ids={x.get('orderId') for x in broker_orders if x.get('orderId')}
        if local_ids!=broker_ids: issues.append('order book mismatch')
        return {'ok':not issues,'issues':issues,'entries_blocked':bool(issues)}
