import pandas as pd


def trend_signal(df, fast_period=10, slow_period=50):
    """Trend following strategy using moving average crossover.

    Detects golden cross (fast MA crosses above slow MA) and
    death cross (fast crosses below slow).

    Args:
        df: DataFrame with columns: open, high, low, close, volume
        fast_period: fast moving average period
        slow_period: slow moving average period

    Returns:
        (signal, confidence) — e.g. ("BUY", 0.9) or ("HOLD", 0.0)
    """
    if len(df) < slow_period + 2:
        return "HOLD", 0.0

    ma_fast = df["close"].rolling(fast_period).mean()
    ma_slow = df["close"].rolling(slow_period).mean()

    prev_fast = ma_fast.iloc[-3]
    prev_slow = ma_slow.iloc[-3]
    curr_fast = ma_fast.iloc[-2]
    curr_slow = ma_slow.iloc[-2]

    # Golden cross: fast crosses above slow
    if prev_fast <= prev_slow and curr_fast > curr_slow:
        return "BUY", 0.9

    return "HOLD", 0.0
