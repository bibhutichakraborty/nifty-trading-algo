class OptionChainUnavailable(RuntimeError): pass
class OptionChainReader:
    def __init__(self, adapter): self.adapter=adapter
    def get(self, *args, **kwargs):
        raise OptionChainUnavailable('Option-chain request schema is not enabled in this read-only adapter. Resolve contracts from validated instrument master and quotes.')
