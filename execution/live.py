import csv
import os
from datetime import datetime, timezone

import ccxt
from dotenv import load_dotenv

from risk.position_sizer import calculate_position
from risk.stop_loss import calculate_stop_loss, is_stop_triggered
from risk.circuit_breaker import CircuitBreaker
from risk.regime import detect_regime, get_regime_params
from risk.trailing_stop import TrailingStop
from notifications.telegram import TelegramNotifier
from risk.rl_sizer import RLPositionSizer

load_dotenv()

TRADES_CSV = os.path.join(os.path.dirname(__file__), "..", "logs", "trades.csv")
CSV_HEADERS = ["timestamp", "action", "signal", "price", "size", "stop_loss", "pnl", "balance"]


class LiveTrader:
    def __init__(self):
        api_key = os.getenv("KRAKEN_API_KEY")
        api_secret = os.getenv("KRAKEN_API_SECRET")

        if not api_key or not api_secret:
            raise RuntimeError("KRAKEN_API_KEY and KRAKEN_API_SECRET must be set in .env")

        self.exchange = ccxt.kraken({
            "apiKey": api_key,
            "secret": api_secret,
            "enableRateLimit": True,
        })

        self.position = None
        self.trailing_stop = None
        self.regime = "RANGING"
        self.circuit_breaker = CircuitBreaker()
        self.notifier = TelegramNotifier()
        self.rl_sizer = RLPositionSizer()
        self.balance = self._fetch_balance()
        self.peak_balance = self.balance
        self._ensure_csv()

    def _fetch_balance(self):
        """Fetch USD balance from Kraken."""
        balances = self.exchange.fetch_balance()
        return float(balances.get("USD", {}).get("free", 0.0))

    def _ensure_csv(self):
        os.makedirs(os.path.dirname(TRADES_CSV), exist_ok=True)
        if not os.path.exists(TRADES_CSV):
            with open(TRADES_CSV, "w", newline="") as f:
                writer = csv.writer(f)
                writer.writerow(CSV_HEADERS)

    def _log_trade(self, action, signal, price, size, stop_loss, pnl):
        with open(TRADES_CSV, "a", newline="") as f:
            writer = csv.writer(f)
            writer.writerow([
                datetime.now(timezone.utc).isoformat(),
                action,
                signal,
                f"{price:.2f}",
                f"{size:.6f}",
                f"{stop_loss:.2f}" if stop_loss else "",
                f"{pnl:.2f}" if pnl else "",
                f"{self.balance:.2f}",
            ])

    def execute(self, signal, current_price, df=None, consensus=0.0):
        """Process a signal at the current price with real Kraken orders.

        Args:
            signal: "BUY" or "HOLD"
            current_price: latest BTC price
            df: OHLCV DataFrame for regime detection (optional)
            consensus: ensemble consensus score for RL sizing

        Returns a description of the action taken.
        """
        self.balance = self._fetch_balance()
        if self.balance > self.peak_balance:
            self.peak_balance = self.balance

        if df is not None:
            self.regime = detect_regime(df)
        regime_params = get_regime_params(self.regime)

        if self.circuit_breaker.check(self.balance):
            self.notifier.notify_circuit_breaker(self.balance, self.circuit_breaker.threshold)
            return self.circuit_breaker.status(self.balance)

        # Check trailing stop on existing position
        if self.position and self.trailing_stop:
            if self.trailing_stop.update(current_price):
                return self._close_position(current_price, reason="TRAILING_STOP", df=df, consensus=consensus)

        # Check hard stop loss on existing position
        if self.position and is_stop_triggered(current_price, self.position["stop_loss"]):
            return self._close_position(current_price, reason="STOP_LOSS", df=df, consensus=consensus)

        # Open new position if signal is BUY and no open position
        if signal == "BUY" and self.position is None:
            rl_mult = 1.0
            if df is not None:
                rl_mult = self.rl_sizer.get_size_multiplier(
                    df, consensus, self.balance, self.peak_balance
                )
            combined_mult = regime_params["position_size_mult"] * rl_mult

            size_usd, size_btc = calculate_position(
                self.balance, current_price,
                has_open_position=False,
                size_mult=combined_mult,
            )
            if size_btc > 0:
                return self._open_position(
                    current_price, signal, size_usd, size_btc,
                    regime_params["stop_loss_pct"],
                )

        if self.position:
            trail_status = self.trailing_stop.status() if self.trailing_stop else "N/A"
            return (
                f"HOLDING @ ${self.position['entry_price']:.2f} "
                f"(stop: ${self.position['stop_loss']:.2f}, trail: {trail_status})"
            )

        return "NO SIGNAL — waiting"

    def _open_position(self, price, signal, size_usd, size_btc, stop_loss_pct):
        order = self.exchange.create_market_buy_order("BTC/USD", size_btc)
        filled_price = order.get("average", price)
        filled_amount = order.get("filled", size_btc)

        stop_loss = calculate_stop_loss(filled_price, stop_loss_pct)

        self.position = {
            "entry_price": filled_price,
            "size_usd": size_usd,
            "size_btc": filled_amount,
            "stop_loss": stop_loss,
            "order_id": order.get("id"),
        }
        self.trailing_stop = TrailingStop(filled_price)

        self.balance = self._fetch_balance()
        self._log_trade("BUY", signal, filled_price, filled_amount, stop_loss, 0)
        self.notifier.notify_trade_opened("BUY", filled_amount, filled_price, stop_loss, self.regime)
        return f"LIVE BOUGHT {filled_amount:.6f} BTC @ ${filled_price:.2f} (stop: ${stop_loss:.2f})"

    def _close_position(self, price, reason="MANUAL", df=None, consensus=0.0):
        size_btc = self.position["size_btc"]

        order = self.exchange.create_market_sell_order("BTC/USD", size_btc)
        filled_price = order.get("average", price)

        entry = self.position["entry_price"]
        pnl = (filled_price - entry) * size_btc
        pnl_pct = (filled_price - entry) / entry * 100
        self.balance = self._fetch_balance()

        self._log_trade("SELL", reason, filled_price, size_btc, 0, pnl)
        self.notifier.notify_trade_closed(reason, filled_price, pnl, self.balance)

        if df is not None:
            self.rl_sizer.update(pnl_pct, df, consensus, self.balance, self.peak_balance)

        self.position = None
        self.trailing_stop = None
        return f"LIVE SOLD @ ${filled_price:.2f} ({reason}) — PnL: ${pnl:.2f} — Balance: ${self.balance:.2f}"

    def get_last_trades(self, n=3):
        """Return the last n trades from the CSV."""
        try:
            with open(TRADES_CSV, "r") as f:
                reader = csv.DictReader(f)
                rows = list(reader)
                return rows[-n:] if rows else []
        except FileNotFoundError:
            return []
