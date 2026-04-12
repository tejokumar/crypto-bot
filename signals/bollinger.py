import pandas as pd


def bollinger_signal(df, period=20, num_std=2):
    """Bollinger Band mean reversion signal.

    Generates a BUY signal when the most recent completed candle's
    close touches or drops below the lower Bollinger Band.

    Confidence scales with how far below the band the price is.

    Args:
        df: DataFrame with columns: open, high, low, close, volume
        period: SMA lookback period
        num_std: number of standard deviations for the bands

    Returns:
        (signal, confidence) — e.g. ("BUY", 0.85) or ("HOLD", 0.0)
    """
    if len(df) < period + 1:
        return "HOLD", 0.0

    sma = df["close"].rolling(window=period).mean()
    std = df["close"].rolling(window=period).std()
    lower_band = sma - (num_std * std)

    # Check most recent completed candle
    idx = -2
    price = df["close"].iloc[idx]
    band = lower_band.iloc[idx]

    if price <= band:
        # Confidence scales with distance below band (capped)
        deviation = (band - price) / (std.iloc[idx] + 1e-10)
        confidence = min(0.75 + deviation * 0.1, 0.95)
        return "BUY", confidence
    return "HOLD", 0.0
