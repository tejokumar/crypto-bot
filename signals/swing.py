import pandas as pd


def detect_swing_low(df, lookback=5, vol_period=20, vol_threshold=1.2):
    """Detect swing lows with volume confirmation.

    A swing low occurs when the current candle's low is the lowest
    in a window of `lookback` candles on each side, AND volume is
    above `vol_threshold` times the `vol_period`-period average.

    Confidence is based on volume ratio and price position relative
    to recent range.

    Args:
        df: DataFrame with columns: open, high, low, close, volume
        lookback: number of candles on each side for local minimum
        vol_period: rolling window for average volume
        vol_threshold: volume must exceed avg * this multiplier

    Returns:
        (signal, confidence) — e.g. ("BUY", 0.85) or ("HOLD", 0.0)
    """
    if len(df) < lookback * 2 + vol_period:
        return "HOLD", 0.0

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
    volume_ratio = df["volume"].iloc[idx] / avg_volume.iloc[idx]
    has_volume = volume_ratio > vol_threshold

    if is_local_min and has_volume:
        # Confidence based on volume strength and price position
        confidence = 0.7
        if volume_ratio > 1.5:
            confidence += 0.1
        if volume_ratio > 2.0:
            confidence += 0.05

        # Price position: how close to recent range low
        recent = df["close"].iloc[-vol_period:]
        price_position = (df["close"].iloc[idx] - recent.min()) / (recent.max() - recent.min() + 1e-10)
        if price_position < 0.3:
            confidence += 0.1

        return "BUY", min(confidence, 1.0)
    return "HOLD", 0.0
