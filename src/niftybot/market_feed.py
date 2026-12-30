import logging, time
log=logging.getLogger(__name__)
class FeedHealth:
    def __init__(self, stale_after=20): self.last_tick=None; self.stale_after=stale_after; self.connected=False
    def on_connect(self): self.connected=True
    def on_disconnect(self): self.connected=False
    def on_tick(self): self.last_tick=time.time()
    def healthy(self): return self.connected and self.last_tick is not None and time.time()-self.last_tick<=self.stale_after
class ReconnectingFeed:
    """Transport-neutral watchdog. Integrate Dhan SDK websocket callbacks here."""
    def __init__(self, health=None): self.health=health or FeedHealth()
    def require_healthy(self):
        if not self.health.healthy(): raise RuntimeError('Market feed disconnected or stale; entries blocked')
