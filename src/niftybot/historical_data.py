class HistoricalDataUnavailable(RuntimeError): pass
class HistoricalDataProvider:
    """Fail-closed placeholder until Dhan's subscribed expired-option schema is confirmed for this account.

    Dhan advertises historical intraday and expired-option data, but this build does not
    guess request/response fields or infer option OHLC from index candles.
    """
    def fetch_option_candles(self, *args, **kwargs):
        raise HistoricalDataUnavailable('Expired-option candle endpoint schema/account entitlement has not been validated. Supply verified exported option candles instead.')
