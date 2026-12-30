from dataclasses import dataclass
@dataclass
class RiskState:
    trading_date: str
    trades: int=0
    realised_pnl: float=0.0
    open_positions: int=0
    killed: bool=False
class RiskManager:
    def __init__(self, state, capital=100000, risk_per_trade=500, daily_loss=1500, max_trades=2, max_deploy=.70, persist=None):
        self.state=state; self.capital=capital; self.risk=risk_per_trade; self.daily_loss=daily_loss; self.max_trades=max_trades; self.max_deploy=max_deploy; self.persist=persist or (lambda state: None)
    def _save(self): self.persist(self.state.__dict__)
    def can_enter(self, premium, lot_size, stop_pct, deployed=0):
        if self.state.killed or self.state.realised_pnl<=-self.daily_loss: return False,'kill switch/daily loss limit'
        if self.state.trades>=self.max_trades: return False,'maximum daily trades reached'
        if self.state.open_positions: return False,'position already open'
        if premium<=0 or lot_size<=0 or not 0<stop_pct<1: return False,'invalid sizing inputs'
        per_lot=premium*stop_pct*lot_size; capital=premium*lot_size
        if per_lot>self.risk: return False,'minimum lot risk exceeds risk budget'
        if capital+deployed>self.capital*self.max_deploy: return False,'capital deployment limit'
        return True,'approved'
    def kill(self): self.state.killed=True; self._save()
    def record_trade(self,pnl): self.state.trades+=1; self.state.realised_pnl+=pnl; self.state.open_positions=0; self._save()
