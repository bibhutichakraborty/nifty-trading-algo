from dataclasses import dataclass
from pathlib import Path
import os
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / '.env')

@dataclass(frozen=True)
class Settings:
    mode: str = os.getenv('TRADING_MODE', 'PAPER').upper()
    client_id: str = os.getenv('DHAN_CLIENT_ID', '')
    access_token: str = os.getenv('DHAN_ACCESS_TOKEN', '')
    telegram_token: str = os.getenv('TELEGRAM_BOT_TOKEN', '')
    telegram_chat_id: str = os.getenv('TELEGRAM_CHAT_ID', '')
    capital: float = float(os.getenv('STARTING_CAPITAL', '100000'))
    breakout_buffer: float = float(os.getenv('BREAKOUT_BUFFER', '0'))
    stop_loss_pct: float = float(os.getenv('OPTION_STOP_LOSS_PCT', '0.20'))
    target_pct: float = float(os.getenv('OPTION_TARGET_PCT', '0.30'))
    risk_per_trade: float = float(os.getenv('RISK_PER_TRADE', '500'))
    max_trades_per_day: int = int(os.getenv('MAX_TRADES_PER_DAY', '3'))
    max_deployment_pct: float = float(os.getenv('MAX_DEPLOYMENT_PCT', '0.70'))
    daily_loss_limit: float = float(os.getenv('DAILY_LOSS_LIMIT', '1500'))
    db_path: str = os.getenv('DB_PATH', str(ROOT / 'data' / 'niftybot.sqlite3'))

    def validate(self):
        if self.mode not in {'BACKTEST', 'PAPER', 'LIVE'}:
            raise ValueError('TRADING_MODE must be BACKTEST, PAPER, or LIVE')
        if self.mode == 'LIVE':
            raise RuntimeError('LIVE execution is hard-disabled in this build.')
        if self.capital <= 0:
            raise ValueError('STARTING_CAPITAL must be positive')
        if not 0 <= self.breakout_buffer <= 500:
            raise ValueError('BREAKOUT_BUFFER outside safe range')
        if not 0 < self.stop_loss_pct < 1:
            raise ValueError('OPTION_STOP_LOSS_PCT must be between 0 and 1')
        if self.target_pct <= 0:
            raise ValueError('OPTION_TARGET_PCT must be positive')
        if self.risk_per_trade <= 0 or self.daily_loss_limit <= 0:
            raise ValueError('Risk limits must be positive')
        if self.max_trades_per_day < 1:
            raise ValueError('MAX_TRADES_PER_DAY must be at least 1')
        if not 0 < self.max_deployment_pct <= 1:
            raise ValueError('MAX_DEPLOYMENT_PCT must be in (0, 1]')
        return self

settings = Settings()
