import pytest
from config.settings import Settings
from src.niftybot.market_feed import FeedHealth,ReconnectingFeed

def test_live_mode_fails_closed():
    with pytest.raises(RuntimeError): Settings(mode='LIVE').validate()

def test_stale_feed_blocks():
    f=FeedHealth(); f.on_connect(); assert not f.healthy()
    with pytest.raises(RuntimeError): ReconnectingFeed(f).require_healthy()
