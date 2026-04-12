#!/usr/bin/env python3
"""Crypto Trading Bot — Paper & Live Modes"""

import os
import sys
from datetime import datetime, timezone

from dotenv import load_dotenv

from data.fetcher import fetch_ohlcv, get_current_price
from signals.ensemble import ensemble_signal
from execution.paper import PaperTrader
from notifications.telegram import TelegramNotifier

load_dotenv()

LIVE_MODE = "--live" in sys.argv or os.getenv("MODE", "paper").lower() == "live"


def get_trader():
    """Return the appropriate trader based on mode."""
    if LIVE_MODE:
        from execution.live import LiveTrader
        return LiveTrader()
    return PaperTrader()


def format_signal(name, signal, confidence):
    """Format a signal line with confidence percentage."""
    if signal == "BUY":
        return f"{name:18s} BUY  ({confidence:.0%})"
    return f"{name:18s} HOLD"


def print_dashboard(price, signal, consensus, details, action, trader):
    """Print a simple terminal dashboard."""
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    trades = trader.get_last_trades(3)
    mode = "LIVE" if LIVE_MODE else "PAPER"

    print("\n" + "=" * 60)
    print(f"  CRYPTO BOT — {mode} MODE        {now}")
    print("=" * 60)
    print(f"  BTC/USD Price:   ${price:,.2f}")
    print(f"  Balance:         ${trader.balance:,.2f}")
    print(f"  Market Regime:   {trader.regime}")
    print(f"  RL Agent:        {trader.rl_sizer.status()}")
    print(f"  Circuit Breaker: {trader.circuit_breaker.status(trader.balance)}")
    print("-" * 60)
    print(f"  Signals:")
    print(f"    {format_signal('Swing (30%)', details['swing']['signal'], details['swing']['confidence'])}")
    print(f"    {format_signal('Mean Revert (25%)', details['mean_reversion']['signal'], details['mean_reversion']['confidence'])}")
    print(f"    {format_signal('Momentum (25%)', details['momentum']['signal'], details['momentum']['confidence'])}")
    print(f"    {format_signal('Trend (20%)', details['trend']['signal'], details['trend']['confidence'])}")
    print(f"  Ensemble:        {signal}  (consensus: {consensus:.0%})")
    sent = details.get("sentiment", {})
    sent_score = sent.get("score", 0.0)
    sent_confirms = "YES" if sent.get("confirms", True) else "VETO"
    sent_articles = sent.get("articles", 0)
    print(f"  Sentiment:       {sent_score:+.2f} ({sent_articles} articles) — {sent_confirms}")
    print(f"  Action:          {action}")
    print("-" * 60)

    if trader.position:
        pos = trader.position
        print(f"  Open Position:   {pos['size_btc']:.6f} BTC @ ${pos['entry_price']:,.2f}")
        print(f"  Stop Loss:       ${pos['stop_loss']:,.2f}")
        unrealized = (price - pos["entry_price"]) * pos["size_btc"]
        print(f"  Unrealized PnL:  ${unrealized:,.2f}")
        if trader.trailing_stop:
            print(f"  Trailing Stop:   {trader.trailing_stop.status()}")
        print("-" * 60)

    print("  Last Trades:")
    if trades:
        for t in trades:
            pnl = t.get("pnl", "")
            pnl_str = f"  PnL: ${float(pnl):,.2f}" if pnl else ""
            print(f"    {t['timestamp'][:19]}  {t['action']:4s}  ${float(t['price']):,.2f}{pnl_str}")
    else:
        print("    (none)")
    print("=" * 60 + "\n")


def run_once():
    """Execute one iteration of the trading loop."""
    notifier = TelegramNotifier()
    try:
        print("Fetching market data...")
        df = fetch_ohlcv(symbol="BTC/USD", timeframe="1h", limit=100)
        price = get_current_price(symbol="BTC/USD")

        signal, consensus, details = ensemble_signal(df)

        trader = get_trader()
        action = trader.execute(signal, price, df=df, consensus=consensus)

        print_dashboard(price, signal, consensus, details, action, trader)
    except Exception as e:
        notifier.notify_error(str(e))
        raise


def main():
    mode = "LIVE" if LIVE_MODE else "PAPER"

    if LIVE_MODE:
        print("=" * 60)
        print("  WARNING: LIVE MODE — real orders will be placed on Kraken")
        print("=" * 60)

    if "--once" in sys.argv:
        run_once()
        return

    from apscheduler.schedulers.blocking import BlockingScheduler

    print(f"Starting bot in {mode} mode — running every 1h")
    print("Press Ctrl+C to stop\n")

    run_once()

    scheduler = BlockingScheduler()
    scheduler.add_job(run_once, "interval", hours=1)

    try:
        scheduler.start()
    except KeyboardInterrupt:
        print("\nBot stopped.")


if __name__ == "__main__":
    main()
