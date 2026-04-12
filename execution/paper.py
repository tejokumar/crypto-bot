import csv
import os
from datetime import datetime, timezone

from risk.position_sizer import calculate_position, STARTING_BALANCE
from risk.stop_loss import calculate_stop_loss, is_stop_triggered
from risk.circuit_breaker import CircuitBreaker

TRADES_CSV = os.path.join(os.path.dirname(__file__), "..", "logs", "trades.csv")
CSV_HEADERS = ["timestamp", "action", "signal", "price", "size", "stop_loss", "pnl", "balance"]


class PaperTrader:
    def __init__(self):
        self.balance = STARTING_BALANCE
        self.position = None
        self.circuit_breaker = CircuitBreaker()
        self._ensure_csv()
        self._load_state()

    def _ensure_csv(self):
        os.makedirs(os.path.dirname(TRADES_CSV), exist_ok=True)
        if not os.path.exists(TRADES_CSV):
            with open(TRADES_CSV, "w", newline="") as f:
                writer = csv.writer(f)
                writer.writerow(CSV_HEADERS)

    def _load_state(self):
        """Restore balance from the last trade log entry."""
        try:
            with open(TRADES_CSV, "r") as f:
                reader = csv.DictReader(f)
                rows = list(reader)
                if rows:
                    self.balance = float(rows[-1]["balance"])
        except (FileNotFoundError, ValueError, KeyError):
            pass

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

    def execute(self, signal, current_price):
        """Process a signal at the current price.

        Returns a description of the action taken.
        """
        if self.circuit_breaker.check(self.balance):
            return self.circuit_breaker.status(self.balance)

        # Check stop loss on existing position
        if self.position and is_stop_triggered(current_price, self.position["stop_loss"]):
            return self._close_position(current_price, reason="STOP_LOSS")

        # Open new position if signal is BUY and no open position
        if signal == "BUY" and self.position is None:
            size_usd, size_btc = calculate_position(
                self.balance, current_price, has_open_position=False
            )
            if size_btc > 0:
                return self._open_position(current_price, signal, size_usd, size_btc)

        if self.position:
            return f"HOLDING position @ ${self.position['entry_price']:.2f} (stop: ${self.position['stop_loss']:.2f})"

        return "NO SIGNAL — waiting"

    def _open_position(self, price, signal, size_usd, size_btc):
        stop_loss = calculate_stop_loss(price)

        self.position = {
            "entry_price": price,
            "size_usd": size_usd,
            "size_btc": size_btc,
            "stop_loss": stop_loss,
        }

        self._log_trade("BUY", signal, price, size_btc, stop_loss, 0)
        return f"BOUGHT {size_btc:.6f} BTC @ ${price:.2f} (stop: ${stop_loss:.2f})"

    def _close_position(self, price, reason="MANUAL"):
        entry = self.position["entry_price"]
        size_btc = self.position["size_btc"]
        pnl = (price - entry) * size_btc
        self.balance += pnl

        self._log_trade("SELL", reason, price, size_btc, 0, pnl)
        self.position = None
        return f"SOLD @ ${price:.2f} — PnL: ${pnl:.2f} — Balance: ${self.balance:.2f}"

    def get_last_trades(self, n=3):
        """Return the last n trades from the CSV."""
        try:
            with open(TRADES_CSV, "r") as f:
                reader = csv.DictReader(f)
                rows = list(reader)
                return rows[-n:] if rows else []
        except FileNotFoundError:
            return []
