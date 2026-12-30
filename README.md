# Nifty Trading Algo by Bibhuti

A Python-based NIFTY options trading system built around an Opening Range Breakout (ORB) strategy, Dhan market data, paper trading, and risk management.

## Project Overview

The system is designed to:
- Receive NIFTY market data through the Dhan API.
- Build completed 5-minute candles.
- Identify Opening Range Breakout opportunities.
- Select eligible NIFTY option contracts.
- Simulate trades in paper mode.
- Monitor stop-loss, target, and daily risk limits.
- Display market activity and paper trades through a Streamlit dashboard.

## Safety First

**This project is configured for PAPER trading.**

- Live broker order placement is disabled.
- The paper trading runner does not submit live orders.
- Risk limits are configurable.
- Market data access requires valid Dhan API credentials.
- Paper trading results do not guarantee future performance.

Do not use this project for live trading without further development, testing, and independent verification.

## Default Risk Configuration

| Setting | Value |
|---|---:|
| Starting capital | ₹1,00,000 |
| Risk per trade | ₹500 |
| Maximum daily loss | ₹1,500 |
| Maximum trades per day | 3 |
| Maximum capital deployment | 70% |
| Option stop-loss | 20% |
| Option target | 30% |

These values are configurable through the local environment settings.

## Strategy

The strategy uses an Opening Range Breakout approach:

- Builds the opening range from the first three 5-minute candles.
- Evaluates completed candles for breakouts.
- Uses a configurable breakout buffer and candle confirmation.
- Applies risk checks before simulated trades.
- Monitors open paper positions for stop-loss and target conditions.

## Technology

- Python
- DhanHQ API
- Pandas
- SQLite
- Streamlit
- Pytest

## Project Structure

```text
nifty-trading-algo/
├── app.py
├── config/
├── dashboard.py
├── dashboard/
├── data/
├── reports/
├── scripts/
├── src/
│   └── niftybot/
├── tests/
├── .env.example
├── .gitignore
└── requirements.txt
```

Local databases, logs, credentials, virtual environments, and generated reports should remain outside the public repository.

## Setup on macOS

Clone the repository:

```bash
git clone https://github.com/bibhutichakraborty/nifty-trading-algo.git
cd nifty-trading-algo
```

Create a virtual environment:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Create your local environment file:

```bash
cp .env.example .env
```

Add your own Dhan credentials and configuration to `.env`. Never upload this file to GitHub.

## Running the Project

Run the pre-flight checks:

```bash
python scripts/preflight.py
```

Run the paper trading application:

```bash
python app.py --mode PAPER
```

Run the supervised paper trading session:

```bash
python scripts/run_paper_session.py
```

Start the dashboard:

```bash
streamlit run dashboard.py
```

Run tests:

```bash
python -m pytest -q
```

## Backtesting

The project includes a backtesting script:

```bash
python scripts/run_backtest.py
```

Backtesting requires suitable historical underlying and option data. Results depend on data quality and the assumptions used in the simulation.

## Important Limitations

- This is a development and paper trading project, not a production-certified trading system.
- Paper fills may differ from actual market execution.
- Brokerage, taxes, slippage, liquidity, and other transaction costs may not be fully represented.
- Historical performance does not guarantee future results.
- Always verify API connectivity, contract selection, market data, and risk controls before any trading session.

## Author

**Bibhuti Chakraborty**

Project: **Nifty Trading Algo by Bibhuti**

GitHub: https://github.com/bibhutichakraborty
