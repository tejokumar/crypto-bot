#!/usr/bin/env python3
"""Crypto Trading Bot — Multi-Asset, Paper & Live Modes"""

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

SYMBOLS = ["BTC/USD", "ETH/USD", "SOL/USD"]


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


def print_dashboard(symbol_results, trader):
    """Print a multi-asset terminal dashboard."""
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    trades = trader.get_last_trades(5)
    mode = "LIVE" if LIVE_MODE else "PAPER"

    print("\n" + "=" * 65)
    print(f"  CRYPTO BOT — {mode} MODE        {now}")
    print("=" * 65)
    print(f"  Balance:         ${trader.balance:,.2f}    Positions: {len(trader.positions)}/3")
    print(f"  Market Regime:   {trader.regime}")
    print(f"  RL Agent:        {trader.rl_sizer.status()}")
    print(f"  Circuit Breaker: {trader.circuit_breaker.status(trader.balance)}")

    for result in symbol_results:
        sym = result["symbol"]
        price = result["price"]
        details = result["details"]
        signal = result["signal"]
        consensus = result["consensus"]
        action = result["action"]
        sent = details.get("sentiment", {})

        print("-" * 65)
        print(f"  {sym}  ${price:,.2f}")
        print(f"    {format_signal('Swing (30%)', details['swing']['signal'], details['swing']['confidence'])}")
        print(f"    {format_signal('Mean Revert (25%)', details['mean_reversion']['signal'], details['mean_reversion']['confidence'])}")
        print(f"    {format_signal('Momentum (25%)', details['momentum']['signal'], details['momentum']['confidence'])}")
        print(f"    {format_signal('Trend (20%)', details['trend']['signal'], details['trend']['confidence'])}")
        sent_score = sent.get("score", 0.0)
        sent_confirms = "YES" if sent.get("confirms", True) else "VETO"
        sent_articles = sent.get("articles", 0)
        print(f"    Ensemble:      {signal}  (consensus: {consensus:.0%})")
        print(f"    Sentiment:     {sent_score:+.2f} ({sent_articles} articles) — {sent_confirms}")
        print(f"    Action:        {action}")

        if sym in trader.positions:
            pos = trader.positions[sym]
            unrealized = (price - pos["entry_price"]) * pos["size_asset"]
            trail = trader.trailing_stops.get(sym)
            trail_status = trail.status() if trail else "N/A"
            print(f"    Position:      {pos['size_asset']:.8f} @ ${pos['entry_price']:,.2f}")
            print(f"    Stop: ${pos['stop_loss']:,.2f}  Trail: {trail_status}  PnL: ${unrealized:,.2f}")

    print("-" * 65)
    print("  Last Trades:")
    if trades:
        for t in trades:
            pnl = t.get("pnl", "")
            pnl_str = f"  PnL: ${float(pnl):,.2f}" if pnl else ""
            sym = t.get("symbol", "???")
            print(f"    {t['timestamp'][:19]}  {t['action']:4s} {sym:8s} ${float(t['price']):,.2f}{pnl_str}")
    else:
        print("    (none)")
    print("=" * 65 + "\n")


def run_once():
    """Execute one iteration of the trading loop for all symbols."""
    notifier = TelegramNotifier()
    try:
        trader = get_trader()
        symbol_results = []

        for symbol in SYMBOLS:
            print(f"Fetching {symbol}...")
            df = fetch_ohlcv(symbol=symbol, timeframe="1h", limit=100)
            price = get_current_price(symbol=symbol)

            signal, consensus, details = ensemble_signal(df, symbol=symbol)
            action = trader.execute(symbol, signal, price, df=df, consensus=consensus)

            symbol_results.append({
                "symbol": symbol,
                "price": price,
                "signal": signal,
                "consensus": consensus,
                "details": details,
                "action": action,
            })

        print_dashboard(symbol_results, trader)
    except Exception as e:
        notifier.notify_error(str(e))
        raise


def main():
    mode = "LIVE" if LIVE_MODE else "PAPER"

    if LIVE_MODE:
        print("=" * 65)
        print("  WARNING: LIVE MODE — real orders will be placed on Kraken")
        print("=" * 65)

    print(f"Symbols: {', '.join(SYMBOLS)}")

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
