from signals.swing import detect_swing_low
from signals.bollinger import bollinger_signal


def ensemble_signal(df):
    """Ensemble vote — only returns BUY if both signals agree.

    Args:
        df: DataFrame with columns: open, high, low, close, volume

    Returns:
        "BUY" if both swing detector and Bollinger agree, else "HOLD"
    """
    swing = detect_swing_low(df)
    bollinger = bollinger_signal(df)

    if swing == "BUY" and bollinger == "BUY":
        return "BUY"
    return "HOLD"
