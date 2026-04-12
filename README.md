# Crypto Trading Bot

A Kraken-based crypto trading bot built for learning and experimentation. Trades BTC/USD, ETH/USD, and SOL/USD using a multi-strategy ensemble voting system with four independent signals — only trades when the weighted consensus exceeds 60%.

Starting capital: $100. Max 3 open positions. Timeframe: 1h candles.

## Features

- **Paper mode** (default) — simulates trades and logs to CSV, no real orders
- **Live mode** — places real market orders on Kraken, requires explicit `--live` flag
- **4-strategy ensemble** — swing, mean reversion, momentum, and trend following with weighted confidence voting
- **Risk controls** — $20 max position size, 3% hard stop loss, circuit breaker at $85, trailing stops
- **Market regime detection** — classifies market as VOLATILE, TRENDING, or RANGING and adapts risk parameters
- **RL position sizing** — Q-learning agent that learns optimal position sizes from trade outcomes
- **Telegram notifications** — alerts on trade open/close, errors, and circuit breaker trips
- **GitHub Actions automation** — runs every 15 minutes for free, zero infrastructure cost
- **Terminal dashboard** — shows current price, signals, open position, circuit breaker status, and recent trades

## Project Structure

```
├── bot.py              Main entry point
├── data/
│   └── fetcher.py      Kraken OHLCV data via ccxt
├── signals/
│   ├── swing.py        Swing low detection with volume confirmation (30%)
│   ├── bollinger.py    Bollinger Band mean reversion (25%)
│   ├── momentum.py     RSI + Rate of Change momentum (25%)
│   ├── trend.py        Moving average crossover trend following (20%)
│   ├── sentiment.py    CryptoCompare news sentiment filter
│   └── ensemble.py     Weighted confidence voting (60% threshold)
├── execution/
│   ├── paper.py        Paper trading engine with CSV logging
│   └── live.py         Live trading engine with real Kraken orders
├── risk/
│   ├── position_sizer.py   $20 max position, 1 open position limit
│   ├── stop_loss.py        3% hard stop loss (regime-adjusted)
│   ├── trailing_stop.py    Activates at 3% profit, closes on 2.5% drawdown
│   ├── circuit_breaker.py  Halts trading below $85 balance
│   ├── regime.py           Market regime detection + adaptive parameters
│   └── rl_sizer.py        Q-learning RL agent for dynamic position sizing
├── notifications/
│   └── telegram.py     Telegram alerts on trades, errors, circuit breaker
├── .github/workflows/
│   └── trading-bot.yml GitHub Actions workflow (every 15 min)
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

### GitHub Actions (automated)

The bot can run automatically via GitHub Actions every 15 minutes at zero cost. To enable:

1. Add your secrets in GitHub: Settings > Secrets > Actions
   - `KRAKEN_API_KEY`, `KRAKEN_API_SECRET`
   - `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`
   - `CRYPTOCOMPARE_API_KEY`
2. The workflow at `.github/workflows/trading-bot.yml` runs automatically
3. RL state and trade logs persist across runs via GitHub Actions cache
4. To switch to live mode, change `MODE: paper` to `MODE: live` in the workflow

## Signal Stack

Four strategies vote independently with confidence scores. The ensemble aggregates weighted votes and only triggers a BUY when consensus exceeds 60%.

| Strategy | Weight | Description |
|----------|--------|-------------|
| **Swing Low** | 30% | Local price minima with volume confirmation (> 1.2x 20-period avg) |
| **Mean Reversion** | 25% | Bollinger Band — buy when price touches lower band (2 std, 20 SMA) |
| **Momentum** | 25% | RSI + Rate of Change — strong momentum or oversold reversal |
| **Trend Following** | 20% | Moving average crossover — fast (10) crosses above slow (50) |

### Sentiment Filter (CryptoCompare)

Sentiment is confirmatory, not predictive. The bot fetches recent crypto news from CryptoCompare and sends headlines to **Claude Haiku** for nuanced sentiment scoring. Unlike keyword matching, the LLM understands context (e.g., "rally fails" is bearish). If the score drops below -0.3, the trade is vetoed. Requires `CRYPTOCOMPARE_API_KEY` and `ANTHROPIC_API_KEY` in `.env` (optional — returns neutral if not set). Estimated cost: ~$6/month.

## Trading Rules

- Max position size: $20 per trade (adjusted by market regime)
- Hard stop loss: 3% on every trade (regime-adjusted: tighter in ranging, wider in volatile)
- Trailing stop: activates after 3% profit, closes on 2.5% drawdown from peak
- Max 3 open positions at a time (one per symbol: BTC, ETH, SOL)
- Circuit breaker: halts trading if account drops below $85
- API key must have NO withdrawal permissions

## Market Regime Detection

The bot classifies the market into three regimes and adapts risk parameters:

| Regime | Stop Loss | Take Profit | Position Size |
|--------|-----------|-------------|---------------|
| **VOLATILE** | 4.5% (wider) | 6% (same) | 50% (reduced) |
| **TRENDING** | 3.6% (slightly wider) | 9% (bigger) | 100% (full) |
| **RANGING** | 2.4% (tighter) | 4.2% (smaller) | 80% (slightly reduced) |

## Reinforcement Learning Position Sizing

A Q-learning agent learns optimal position sizes from trade outcomes. It observes market state (volatility, trend strength, recent win rate, drawdown, signal confidence) and selects from 5 position size options (20%, 33%, 50%, 70%, 100% of max). After each trade, it receives a reward based on PnL and updates its Q-table. The Q-table persists to `rl_state.json` across runs, allowing the agent to learn continuously.
