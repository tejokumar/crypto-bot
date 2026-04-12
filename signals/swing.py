import pandas as pd


def detect_swing_low(df, lookback=5, vol_period=20, vol_threshold=1.2):
    """Detect swing lows with volume confirmation.

    A swing low occurs when the current candle's low is the lowest
    in a window of `lookback` candles on each side, AND volume is
    above `vol_threshold` times the `vol_period`-period average.

    Args:
        df: DataFrame with columns: open, high, low, close, volume
        lookback: number of candles on each side for local minimum
        vol_period: rolling window for average volume
        vol_threshold: volume must exceed avg * this multiplier

    Returns:
        "BUY" if the most recent completed candle is a swing low, else "HOLD"
    """
    if len(df) < lookback * 2 + vol_period:
        return "HOLD"

    avg_volume = df["volume"].rolling(window=vol_period).mean()

    # Check the most recent completed candle (second to last, since last may be incomplete)
    idx = -2
    candle_low = df["low"].iloc[idx]

    # Check if it's a local minimum within the lookback window
    start = idx - lookback
    end = idx + lookback + 1
    window = df["low"].iloc[start:end] if end <= 0 else df["low"].iloc[start:]

    is_local_min = candle_low <= window.min()

    # Volume confirmation
    has_volume = df["volume"].iloc[idx] > avg_volume.iloc[idx] * vol_threshold

    if is_local_min and has_volume:
        return "BUY"
    return "HOLD"
