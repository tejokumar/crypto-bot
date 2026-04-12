import pandas as pd


def bollinger_signal(df, period=20, num_std=2):
    """Bollinger Band mean reversion signal.

    Generates a BUY signal when the most recent completed candle's
    close touches or drops below the lower Bollinger Band.

    Args:
        df: DataFrame with columns: open, high, low, close, volume
        period: SMA lookback period
        num_std: number of standard deviations for the bands

    Returns:
        "BUY" if close <= lower band, else "HOLD"
    """
    if len(df) < period + 1:
        return "HOLD"

    sma = df["close"].rolling(window=period).mean()
    std = df["close"].rolling(window=period).std()
    lower_band = sma - (num_std * std)

    # Check most recent completed candle
    idx = -2
    if df["close"].iloc[idx] <= lower_band.iloc[idx]:
        return "BUY"
    return "HOLD"
