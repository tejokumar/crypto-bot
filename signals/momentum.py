import pandas as pd


def momentum_signal(df, rsi_period=14, roc_period=14, vol_period=20, vol_threshold=1.2):
    """Momentum strategy using RSI and Rate of Change.

    Buy signals:
    - Strong momentum: RSI > 55, ROC > 3%, volume above average
    - Oversold reversal: RSI < 30, ROC < -5%

    Args:
        df: DataFrame with columns: open, high, low, close, volume
        rsi_period: lookback for RSI calculation
        roc_period: lookback for Rate of Change
        vol_period: rolling window for average volume
        vol_threshold: volume must exceed avg * this multiplier

    Returns:
        (signal, confidence) — e.g. ("BUY", 0.8) or ("HOLD", 0.0)
    """
    min_rows = max(rsi_period, roc_period, vol_period) + 2
    if len(df) < min_rows:
        return "HOLD", 0.0

    # RSI calculation
    delta = df["close"].diff()
    gain = delta.where(delta > 0, 0.0).rolling(rsi_period).mean()
    loss = (-delta.where(delta < 0, 0.0)).rolling(rsi_period).mean()
    rs = gain / loss
    rsi = 100 - (100 / (1 + rs))

    # Rate of Change (percentage)
    roc = (df["close"].iloc[-2] - df["close"].iloc[-2 - roc_period]) / df["close"].iloc[-2 - roc_period] * 100

    # Volume ratio
    avg_volume = df["volume"].rolling(window=vol_period).mean()
    volume_ratio = df["volume"].iloc[-2] / avg_volume.iloc[-2]

    current_rsi = rsi.iloc[-2]

    # Strong momentum buy
    if current_rsi > 55 and roc > 3 and volume_ratio > vol_threshold:
        return "BUY", 0.8

    # Oversold reversal
    if current_rsi < 30 and roc < -5:
        return "BUY", 0.7

    return "HOLD", 0.0
