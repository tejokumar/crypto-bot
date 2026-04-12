ACTIVATION_THRESHOLD_PCT = 0.03   # activate after 3% profit
DRAWDOWN_LIMIT_PCT = 0.025        # close on 2.5% drawdown from peak


class TrailingStop:
    """Trailing stop that activates after a position reaches a profit threshold.

    Once activated, tracks the peak price and closes the position if
    price drops more than the drawdown limit from the peak.
    """

    def __init__(self, entry_price, activation_pct=ACTIVATION_THRESHOLD_PCT,
                 drawdown_pct=DRAWDOWN_LIMIT_PCT):
        self.entry_price = entry_price
        self.activation_pct = activation_pct
        self.drawdown_pct = drawdown_pct
        self.peak_price = entry_price
        self.activated = False

    def update(self, current_price):
        """Update with latest price and check if trailing stop is triggered.

        Args:
            current_price: latest BTC price

        Returns:
            True if the trailing stop triggers a close
        """
        pnl_pct = (current_price - self.entry_price) / self.entry_price

        # Activate trailing stop once we're in profit by threshold
        if pnl_pct >= self.activation_pct:
            self.activated = True

        # Track peak price
        if current_price > self.peak_price:
            self.peak_price = current_price

        # Check drawdown from peak (only when activated)
        if self.activated:
            drawdown_from_peak = (self.peak_price - current_price) / self.peak_price
            if drawdown_from_peak >= self.drawdown_pct:
                return True

        return False

    def status(self):
        """Return human-readable status."""
        if self.activated:
            return f"ACTIVE (peak: ${self.peak_price:,.2f})"
        return "INACTIVE"
