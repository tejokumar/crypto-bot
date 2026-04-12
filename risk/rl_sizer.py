import json
import os
import random
from collections import defaultdict

STATE_FILE = os.path.join(os.path.dirname(__file__), "..", "rl_state.json")

# Position size options as fraction of max position
SIZE_OPTIONS = [0.2, 0.33, 0.5, 0.7, 1.0]

# Learning parameters
LEARNING_RATE = 0.1
DISCOUNT_FACTOR = 0.95
EPSILON = 0.1  # exploration rate


class RLPositionSizer:
    """Q-learning agent that learns optimal position sizing.

    State is discretized from market conditions:
    - volatility: LOW / HIGH
    - trend_strength: WEAK / STRONG
    - win_rate_recent: LOW / HIGH
    - drawdown: LOW / HIGH
    - signal_confidence: LOW / HIGH

    Actions are position size multipliers from SIZE_OPTIONS.
    """

    def __init__(self, state_file=STATE_FILE):
        self.state_file = state_file
        self.q_table = defaultdict(lambda: {s: 0.0 for s in SIZE_OPTIONS})
        self.trade_count = 0
        self.last_state = None
        self.last_action = None
        self._load_state()

    def _discretize(self, volatility, trend_strength, win_rate, drawdown, confidence):
        """Convert continuous market state into discrete buckets."""
        vol = "HIGH" if volatility > 0.02 else "LOW"
        trend = "STRONG" if trend_strength > 0.3 else "WEAK"
        wr = "HIGH" if win_rate > 0.55 else "LOW"
        dd = "HIGH" if drawdown > 0.1 else "LOW"
        conf = "HIGH" if confidence > 0.7 else "LOW"
        return f"{vol}_{trend}_{wr}_{dd}_{conf}"

    def get_size_multiplier(self, df, confidence, balance, peak_balance):
        """Select a position size multiplier based on market state.

        Uses epsilon-greedy: exploits best known action 90% of the time,
        explores randomly 10%.

        Args:
            df: OHLCV DataFrame for calculating market features
            confidence: ensemble signal confidence
            balance: current account balance
            peak_balance: highest balance achieved

        Returns:
            size multiplier (float from SIZE_OPTIONS)
        """
        volatility, trend_strength, win_rate = self._calculate_features(df)
        drawdown = (peak_balance - balance) / peak_balance if peak_balance > 0 else 0

        state = self._discretize(volatility, trend_strength, win_rate, drawdown, confidence)
        self.last_state = state

        # Epsilon-greedy action selection
        if random.random() < EPSILON:
            action = random.choice(SIZE_OPTIONS)
        else:
            q_values = self.q_table[state]
            action = max(q_values, key=q_values.get)

        self.last_action = action
        return action

    def update(self, pnl_pct, new_df, new_confidence, new_balance, peak_balance):
        """Update Q-values after a trade closes.

        Args:
            pnl_pct: realized PnL as percentage of entry
            new_df: current OHLCV DataFrame
            new_confidence: current ensemble confidence
            new_balance: current balance after trade
            peak_balance: highest balance achieved
        """
        if self.last_state is None or self.last_action is None:
            return

        reward = self._calculate_reward(pnl_pct)

        # Calculate next state
        volatility, trend_strength, win_rate = self._calculate_features(new_df)
        drawdown = (peak_balance - new_balance) / peak_balance if peak_balance > 0 else 0
        next_state = self._discretize(volatility, trend_strength, win_rate, drawdown, new_confidence)

        # Q-learning update
        current_q = self.q_table[self.last_state][self.last_action]
        max_next_q = max(self.q_table[next_state].values())
        new_q = current_q + LEARNING_RATE * (reward + DISCOUNT_FACTOR * max_next_q - current_q)
        self.q_table[self.last_state][self.last_action] = new_q

        self.trade_count += 1
        self.last_state = None
        self.last_action = None
        self._save_state()

    def _calculate_reward(self, pnl_pct):
        """Calculate reward from trade result."""
        reward = pnl_pct / 10  # normalize

        # Bonus for big wins
        if pnl_pct > 5.0:
            reward *= 1.5
        # Extra penalty for big losses
        elif pnl_pct < -3.0:
            reward *= 1.5

        return reward

    def _calculate_features(self, df):
        """Extract market features from OHLCV data."""
        returns = df["close"].pct_change().dropna()

        volatility = returns.tail(30).std() if len(returns) >= 30 else returns.std()

        # Trend strength
        if len(df) >= 30:
            recent = df.tail(30)
            close_change = abs(recent["close"].iloc[-1] - recent["close"].iloc[0])
            avg_range = (recent["high"] - recent["low"]).mean()
            trend_strength = close_change / (avg_range * 30) if avg_range > 0 else 0
        else:
            trend_strength = 0

        # Simplified win rate from recent returns (positive candles / total)
        recent_returns = returns.tail(20)
        win_rate = (recent_returns > 0).sum() / len(recent_returns) if len(recent_returns) > 0 else 0.5

        return volatility, trend_strength, win_rate

    def _save_state(self):
        """Persist Q-table to JSON."""
        state_data = {
            "q_table": {k: {str(a): v for a, v in actions.items()}
                        for k, actions in self.q_table.items()},
            "trade_count": self.trade_count,
        }
        try:
            with open(self.state_file, "w") as f:
                json.dump(state_data, f, indent=2)
        except OSError:
            pass

    def _load_state(self):
        """Load Q-table from JSON."""
        try:
            with open(self.state_file, "r") as f:
                state_data = json.load(f)
            for state_key, actions in state_data.get("q_table", {}).items():
                for action_str, value in actions.items():
                    self.q_table[state_key][float(action_str)] = value
            self.trade_count = state_data.get("trade_count", 0)
        except (FileNotFoundError, json.JSONDecodeError, ValueError):
            pass

    def status(self):
        """Return human-readable status."""
        states = len(self.q_table)
        return f"{self.trade_count} trades learned, {states} states explored"
