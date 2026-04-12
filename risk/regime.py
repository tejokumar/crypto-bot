import pandas as pd

# Base risk parameters
BASE_STOP_LOSS_PCT = 0.03
BASE_TAKE_PROFIT_PCT = 0.06


def detect_regime(df, lookback=30):
    """Classify current market regime.

    Compares recent volatility to historical average and measures
    trend strength to classify the market as:
    - VOLATILE: high volatility, reduce exposure
    - TRENDING: strong directional move, widen targets
    - RANGING: sideways, tighter stops and targets

    Args:
        df: DataFrame with columns: open, high, low, close, volume
        lookback: number of candles to analyze

    Returns:
        regime string: "VOLATILE", "TRENDING", or "RANGING"
    """
    if len(df) < lookback + 10:
        return "RANGING"

    recent = df.tail(lookback)
    returns = recent["close"].pct_change().dropna()
    volatility = returns.std()
    avg_volatility = df["close"].pct_change().dropna().std()

    # Trend strength: net price change vs average candle range
    close_change = abs(recent["close"].iloc[-1] - recent["close"].iloc[0])
    high_low_range = (recent["high"] - recent["low"]).mean()
    trend_strength = close_change / (high_low_range * lookback) if high_low_range > 0 else 0

    if volatility > avg_volatility * 1.5:
        return "VOLATILE"
    elif trend_strength > 0.5:
        return "TRENDING"
    else:
        return "RANGING"


def get_regime_params(regime):
    """Return risk parameters adapted to the current market regime.

    Args:
        regime: "VOLATILE", "TRENDING", or "RANGING"

    Returns:
        dict with stop_loss_pct, take_profit_pct, position_size_mult
    """
    if regime == "VOLATILE":
        return {
            "stop_loss_pct": BASE_STOP_LOSS_PCT * 1.5,      # wider stops
            "take_profit_pct": BASE_TAKE_PROFIT_PCT * 1.0,   # same targets
            "position_size_mult": 0.5,                        # reduce size
        }
    elif regime == "TRENDING":
        return {
            "stop_loss_pct": BASE_STOP_LOSS_PCT * 1.2,      # slightly wider
            "take_profit_pct": BASE_TAKE_PROFIT_PCT * 1.5,   # bigger targets
            "position_size_mult": 1.0,                        # full size
        }
    else:  # RANGING
        return {
            "stop_loss_pct": BASE_STOP_LOSS_PCT * 0.8,      # tighter stops
            "take_profit_pct": BASE_TAKE_PROFIT_PCT * 0.7,   # smaller targets
            "position_size_mult": 0.8,                        # slightly reduced
        }
