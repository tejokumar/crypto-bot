from signals.swing import detect_swing_low
from signals.bollinger import bollinger_signal
from signals.momentum import momentum_signal
from signals.trend import trend_signal
from signals.sentiment import fetch_news_sentiment, sentiment_confirms

# Strategy weights as defined in the article
WEIGHTS = {
    "swing": 0.30,
    "mean_reversion": 0.25,
    "momentum": 0.25,
    "trend": 0.20,
}

CONSENSUS_THRESHOLD = 0.60


def ensemble_signal(df, symbol="BTC/USD"):
    """Multi-strategy ensemble with weighted confidence voting.

    Four strategies vote independently with confidence scores.
    Weighted scores are aggregated — a BUY is only issued if
    the weighted consensus exceeds 60%.

    Args:
        df: DataFrame with columns: open, high, low, close, volume
        symbol: trading pair for sentiment lookup (e.g. "BTC/USD")

    Returns:
        (signal, consensus, details) where:
        - signal: "BUY" or "HOLD"
        - consensus: weighted confidence score (0.0 - 1.0)
        - details: dict of individual strategy results
    """
    swing_sig, swing_conf = detect_swing_low(df)
    bollinger_sig, bollinger_conf = bollinger_signal(df)
    momentum_sig, momentum_conf = momentum_signal(df)
    trend_sig, trend_conf = trend_signal(df)

    details = {
        "swing": {"signal": swing_sig, "confidence": swing_conf},
        "mean_reversion": {"signal": bollinger_sig, "confidence": bollinger_conf},
        "momentum": {"signal": momentum_sig, "confidence": momentum_conf},
        "trend": {"signal": trend_sig, "confidence": trend_conf},
    }

    # Sentiment layer (confirmatory filter)
    # Extract base symbol (e.g. "BTC" from "BTC/USD")
    base_symbol = symbol.split("/")[0]
    sentiment_score, article_count = fetch_news_sentiment(base_symbol)
    details["sentiment"] = {
        "score": sentiment_score,
        "articles": article_count,
        "confirms": sentiment_confirms(sentiment_score),
    }

    # Calculate weighted buy score
    buy_score = 0.0
    for name, result in details.items():
        if name == "sentiment":
            continue
        if result["signal"] == "BUY":
            buy_score += result["confidence"] * WEIGHTS[name]

    # Sentiment veto: strong negative sentiment blocks the trade
    if buy_score >= CONSENSUS_THRESHOLD and details["sentiment"]["confirms"]:
        return "BUY", buy_score, details

    return "HOLD", buy_score, details
