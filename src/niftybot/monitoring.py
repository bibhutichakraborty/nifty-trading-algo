import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path

def configure_logging(path='logs/niftybot.log'):
    Path(path).parent.mkdir(parents=True,exist_ok=True); logger=logging.getLogger(); logger.setLevel(logging.INFO)
    if not logger.handlers:
        h=RotatingFileHandler(path,maxBytes=2_000_000,backupCount=5); h.setFormatter(logging.Formatter('%(asctime)s %(levelname)s %(name)s %(message)s')); logger.addHandler(h)
    return logger
