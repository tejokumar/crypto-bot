# Crypto Trading Bot — CLAUDE.md

## Project Overview
A Kraken-based crypto trading bot built for learning and experimentation.
Starting capital: $100. Instruments: BTC/USD, ETH/USD, SOL/USD. Timeframe: 1h candles.
Max 3 open positions at a time (one per symbol).

## Architecture
- `data/` — OHLCV fetching and caching
- `signals/` — 4-strategy ensemble (swing, bollinger, momentum, trend) with weighted confidence voting
- `risk/` — Position sizing, stop loss, circuit breaker, trailing stop, market regime, RL position sizer
- `execution/` — Order management (paper and live modes)
- `notifications/` — Telegram notifications on trades, errors, circuit breaker
- `logs/` — Trade log CSV, signal log
- `bot.py` — Main entry point

## Tech Stack
- Python 3.11+
- ccxt — Kraken API abstraction
- pandas, numpy — Data manipulation
- python-telegram-bot — Notifications
- anthropic — Claude Haiku for sentiment analysis
- Schedule or APScheduler — Run loop
- GitHub Actions — Zero-cost cloud automation (every 15 min)

## Trading Rules (Non-Negotiable)
- Max position size: $20 per trade (regime-adjusted)
- Hard stop loss: 3% base, adjusted by market regime (VOLATILE wider, RANGING tighter)
- Trailing stop: activates at 3% profit, closes on 2.5% drawdown from peak
- Max 3 open positions at a time (one per symbol)
- Circuit breaker: halt if account drops below $85
- Market regime detection: VOLATILE / TRENDING / RANGING adapts risk params
- RL position sizing: Q-learning agent adapts position size based on market state
- API key has NO withdrawal permissions

## Modes
- PAPER mode: default, logs simulated trades to CSV, no real orders
- LIVE mode: requires explicit flag `--live`, real Kraken orders

## Signal Stack (Weighted Ensemble — 60% consensus threshold)
1. Swing low detection with volume confirmation (30% weight)
2. Bollinger Band mean reversion (25% weight)
3. Momentum — RSI + Rate of Change (25% weight)
4. Trend following — MA crossover, fast 10 / slow 50 (20% weight)
Each strategy returns a signal + confidence score. Ensemble aggregates
weighted confidence and only triggers BUY when consensus >= 60%.
Sentiment layer (CryptoCompare news + Claude Haiku LLM) acts as
confirmatory filter — vetoes BUY if sentiment is strongly negative (< -0.3).

## Development Rules
- Always use a Python virtual environment (`venv/`) — never install packages globally
- Never hardcode API keys — use .env file
- Always test signal changes in paper mode first
- Log every decision with timestamp and reason
- Keep signal generation and execution strictly separated
- Always work in a feature branch — create a PR to merge into main
- Update README.md as needed before creating a PR

## Current Status
- [x] Phase 1: Data pipeline + paper trading
- [x] Phase 2: Risk management layer
- [x] Phase 3: Live execution
