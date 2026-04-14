import csv
import os
from datetime import datetime, timezone

from risk.position_sizer import calculate_position, STARTING_BALANCE
from risk.stop_loss import calculate_stop_loss, is_stop_triggered
from risk.circuit_breaker import CircuitBreaker
from risk.regime import detect_regime, get_regime_params
from risk.trailing_stop import TrailingStop
from notifications.telegram import TelegramNotifier
from risk.rl_sizer import RLPositionSizer

TRADES_CSV = os.path.join(os.path.dirname(__file__), "..", "logs", "trades.csv")
CSV_HEADERS = ["timestamp", "action", "symbol", "signal", "price", "size", "stop_loss", "pnl", "balance"]


class PaperTrader:
    def __init__(self):
        self.balance = STARTING_BALANCE
        self.positions = {}       # symbol -> position dict
        self.trailing_stops = {}  # symbol -> TrailingStop
        self.regime = "RANGING"
        self.circuit_breaker = CircuitBreaker()
        self.notifier = TelegramNotifier()
        self.rl_sizer = RLPositionSizer()
        self.peak_balance = STARTING_BALANCE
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

    def _log_trade(self, action, symbol, signal, price, size, stop_loss, pnl):
        with open(TRADES_CSV, "a", newline="") as f:
            writer = csv.writer(f)
            writer.writerow([
                datetime.now(timezone.utc).isoformat(),
                action,
                symbol,
                signal,
                f"{price:.2f}",
                f"{size:.8f}",
                f"{stop_loss:.2f}" if stop_loss else "",
                f"{pnl:.2f}" if pnl else "",
                f"{self.balance:.2f}",
            ])

    def execute(self, symbol, signal, current_price, df=None, consensus=0.0):
        """Process a signal for a specific symbol.

        Args:
            symbol: trading pair (e.g. "BTC/USD")
            signal: "BUY" or "HOLD"
            current_price: latest price
            df: OHLCV DataFrame for regime detection
            consensus: ensemble consensus score for RL sizing

        Returns a description of the action taken.
        """
        if self.balance > self.peak_balance:
            self.peak_balance = self.balance

        if df is not None:
            self.regime = detect_regime(df)
        regime_params = get_regime_params(self.regime)

        if self.circuit_breaker.check(self.balance):
            self.notifier.notify_circuit_breaker(self.balance, self.circuit_breaker.threshold)
            return self.circuit_breaker.status(self.balance)

        # Check trailing stop on existing position for this symbol
        if symbol in self.positions and symbol in self.trailing_stops:
            if self.trailing_stops[symbol].update(current_price):
                return self._close_position(symbol, current_price, reason="TRAILING_STOP", df=df, consensus=consensus)

        # Check hard stop loss on existing position for this symbol
        if symbol in self.positions and is_stop_triggered(current_price, self.positions[symbol]["stop_loss"]):
            return self._close_position(symbol, current_price, reason="STOP_LOSS", df=df, consensus=consensus)

        # Open new position if signal is BUY and no position for this symbol
        if signal == "BUY" and symbol not in self.positions:
            rl_mult = 1.0
            if df is not None:
                rl_mult = self.rl_sizer.get_size_multiplier(
                    df, consensus, self.balance, self.peak_balance
                )
            combined_mult = regime_params["position_size_mult"] * rl_mult

            size_usd, size_asset = calculate_position(
                self.balance, current_price,
                open_position_count=len(self.positions),
                size_mult=combined_mult,
            )
            if size_asset > 0:
                return self._open_position(
                    symbol, current_price, signal, size_usd, size_asset,
                    regime_params["stop_loss_pct"],
                )

        if symbol in self.positions:
            pos = self.positions[symbol]
            trail = self.trailing_stops.get(symbol)
            trail_status = trail.status() if trail else "N/A"
            return (
                f"HOLDING {symbol} @ ${pos['entry_price']:.2f} "
                f"(stop: ${pos['stop_loss']:.2f}, trail: {trail_status})"
            )

        return "NO SIGNAL"

    def _open_position(self, symbol, price, signal, size_usd, size_asset, stop_loss_pct):
        stop_loss = calculate_stop_loss(price, stop_loss_pct)

        self.positions[symbol] = {
            "entry_price": price,
            "size_usd": size_usd,
            "size_asset": size_asset,
            "stop_loss": stop_loss,
        }
        self.trailing_stops[symbol] = TrailingStop(price)

        self._log_trade("BUY", symbol, signal, price, size_asset, stop_loss, 0)
        self.notifier.notify_trade_opened("BUY", size_asset, price, stop_loss, self.regime, symbol=symbol)
        return f"BOUGHT {size_asset:.8f} {symbol} @ ${price:.2f} (stop: ${stop_loss:.2f})"

    def _close_position(self, symbol, price, reason="MANUAL", df=None, consensus=0.0):
        pos = self.positions[symbol]
        entry = pos["entry_price"]
        size_asset = pos["size_asset"]
        pnl = (price - entry) * size_asset
        pnl_pct = (price - entry) / entry * 100
        self.balance += pnl

        self._log_trade("SELL", symbol, reason, price, size_asset, 0, pnl)
        self.notifier.notify_trade_closed(reason, price, pnl, self.balance, symbol=symbol)

        if df is not None:
            self.rl_sizer.update(pnl_pct, df, consensus, self.balance, self.peak_balance)

        del self.positions[symbol]
        self.trailing_stops.pop(symbol, None)
        return f"SOLD {symbol} @ ${price:.2f} ({reason}) — PnL: ${pnl:.2f} — Balance: ${self.balance:.2f}"

    def get_last_trades(self, n=3):
        """Return the last n trades from the CSV."""
        try:
            with open(TRADES_CSV, "r") as f:
                reader = csv.DictReader(f)
                rows = list(reader)
                return rows[-n:] if rows else []
        except FileNotFoundError:
            return []
