from datetime import date
from .models import Contract

class ContractSelectionError(ValueError): pass

class ContractSelector:
    """Select only from parsed official instrument-master rows; never synthesizes IDs."""
    def __init__(self, contracts): self.contracts=list(contracts)
    def select(self, spot: float, option_type: str, as_of: date):
        if spot <= 0 or option_type not in {'CE','PE'}: raise ContractSelectionError('Invalid spot or option type')
        valid=[c for c in self.contracts if c.expiry>=as_of and c.option_type==option_type and c.lot_size>0 and c.security_id and c.trading_symbol]
        if not valid: raise ContractSelectionError('No active contract in instrument master')
        expiry=min(c.expiry for c in valid)
        exp=[c for c in valid if c.expiry==expiry]
        return min(exp, key=lambda c: abs(c.strike-spot))
