CIRCUIT_BREAKER_THRESHOLD = 85.0


class CircuitBreaker:
    """Halts all trading if account balance drops below the threshold.

    Threshold: $85 (non-negotiable per trading rules).
    Once tripped, the breaker stays active until manually reset.
    """

    def __init__(self, threshold=CIRCUIT_BREAKER_THRESHOLD):
        self.threshold = threshold
        self.tripped = False

    def check(self, balance):
        """Check if the circuit breaker should trip.

        Args:
            balance: current account balance in USD

        Returns:
            True if trading is halted
        """
        if balance < self.threshold:
            self.tripped = True
        return self.tripped

    def reset(self):
        """Manually reset the circuit breaker after review."""
        self.tripped = False

    def status(self, balance):
        """Return a human-readable status string."""
        if self.tripped:
            return f"TRIPPED — balance ${balance:.2f} < ${self.threshold:.2f} — trading halted"
        return f"OK — balance ${balance:.2f} (threshold: ${self.threshold:.2f})"
