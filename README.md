# Crypto Trading Bot

A Kraken-based BTC/USD trading bot built for learning and experimentation. Uses technical analysis signals (swing low detection + Bollinger Bands) with an ensemble voting system — only trades when both signals agree.

Starting capital: $100. Instrument: BTC/USD. Timeframe: 1h candles.

## Features

- **Paper mode** (default) — simulates trades and logs to CSV, no real orders
- **Live mode** — places real market orders on Kraken, requires explicit `--live` flag
- **Ensemble signals** — swing low detector + Bollinger Band mean reversion must both agree to trigger a BUY
- **Risk controls** — $20 max position size, 3% hard stop loss, circuit breaker at $85
- **Terminal dashboard** — shows current price, signals, open position, circuit breaker status, and recent trades

## Project Structure

```
├── bot.py              Main entry point
├── data/
│   └── fetcher.py      Kraken OHLCV data via ccxt
├── signals/
│   ├── swing.py        Swing low detection with volume confirmation
│   ├── bollinger.py    Bollinger Band mean reversion signal
│   └── ensemble.py     Ensemble vote (both must agree)
├── execution/
│   ├── paper.py        Paper trading engine with CSV logging
│   └── live.py         Live trading engine with real Kraken orders
├── risk/
│   ├── position_sizer.py   $20 max position, 1 open position limit
│   ├── stop_loss.py        3% hard stop loss
│   └── circuit_breaker.py  Halts trading below $85 balance
└── logs/               Trade and signal logs
```

## Setup

```bash
# Clone the repo
git clone https://github.com/tejokumar/crypto-bot.git
cd crypto-bot

# Create and activate virtual environment
python3 -m venv venv
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Configure environment variables
cp .env.example .env
# Edit .env with your Kraken API keys and Telegram credentials
```

## Usage

```bash
# Activate the virtual environment
source venv/bin/activate

# Paper mode (default) — no real orders
python bot.py --once          # single run
python bot.py                 # 1h loop

# Live mode �� real orders on Kraken (requires API keys in .env)
python bot.py --live --once   # single run
python bot.py --live          # 1h loop
```

## Signal Stack

1. **Swing Low Detection** — identifies local price minima with volume confirmation (volume must exceed 1.2x the 20-period average)
2. **Bollinger Band Mean Reversion** — triggers when price touches the lower band (2 standard deviations below 20-period SMA)
3. **Ensemble** — only opens a position when both signals agree

## Trading Rules

- Max position size: $20 per trade
- Hard stop loss: 3% on every trade
- Max 1 open position at a time
- Circuit breaker: halts trading if account drops below $85
- API key must have NO withdrawal permissions
