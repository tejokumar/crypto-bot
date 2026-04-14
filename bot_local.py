#!/usr/bin/env python3
"""Local-only crypto trading bot.

Same as bot.py but uses the Claude Code CLI for sentiment analysis
(no Anthropic API key required) and writes to a separate log file so
it can run alongside the cloud bot without clobbering its state.

Designed to be invoked every 15 minutes by the Claude Code scheduled-
tasks runner — each invocation runs `run_once()` and exits.
"""

import os
import sys
from datetime import datetime, timezone

from dotenv import load_dotenv

load_dotenv()

# Redirect the PaperTrader's log file BEFORE importing it, so the
# module-level TRADES_CSV constant is patched in place.
import execution.paper as _paper  # noqa: E402
_LOCAL_TRADES_CSV = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "logs", "trades_local.csv"
)
_paper.TRADES_CSV = _LOCAL_TRADES_CSV

from data.fetcher import fetch_ohlcv, get_current_price  # noqa: E402
from signals.ensemble_local import ensemble_signal  # noqa: E402
from execution.paper import PaperTrader  # noqa: E402
from notifications.telegram import TelegramNotifier  # noqa: E402

# This bot is paper-only by design — no live flag honored.
SYMBOLS = ["BTC/USD", "ETH/USD", "SOL/USD"]


def format_signal(name, signal, confidence):
    if signal == "BUY":
        return f"{name:18s} BUY  ({confidence:.0%})"
    return f"{name:18s} HOLD"


def print_dashboard(symbol_results, trader):
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    trades = trader.get_last_trades(5)

    print("\n" + "=" * 65)
    print(f"  CRYPTO BOT — LOCAL/PAPER MODE   {now}")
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
    notifier = TelegramNotifier()
    try:
        trader = PaperTrader()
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
    print(f"Symbols: {', '.join(SYMBOLS)}")
    print(f"Trade log: {_LOCAL_TRADES_CSV}")

    if "--once" in sys.argv:
        run_once()
        return

    # Standalone scheduler path for manual testing without the Claude
    # Code scheduled-tasks runner. In production, the external
    # scheduler invokes `bot_local.py --once` every 15 minutes.
    from apscheduler.schedulers.blocking import BlockingScheduler

    print("Starting local bot — running every 15 minutes")
    print("Press Ctrl+C to stop\n")

    run_once()

    scheduler = BlockingScheduler()
    scheduler.add_job(run_once, "interval", minutes=15)

    try:
        scheduler.start()
    except KeyboardInterrupt:
        print("\nBot stopped.")


if __name__ == "__main__":
    main()
