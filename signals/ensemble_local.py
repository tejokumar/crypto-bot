"""Ensemble signal using the local Claude-CLI sentiment backend.

Mirror of signals.ensemble but imports signals.sentiment_local so the
sentiment layer uses the `claude` CLI instead of the Anthropic API.
"""

from signals.swing import detect_swing_low
from signals.bollinger import bollinger_signal
from signals.momentum import momentum_signal
from signals.trend import trend_signal
from signals.sentiment_local import fetch_news_sentiment, sentiment_confirms

WEIGHTS = {
    "swing": 0.30,
    "mean_reversion": 0.25,
    "momentum": 0.25,
    "trend": 0.20,
}

CONSENSUS_THRESHOLD = 0.60


def ensemble_signal(df, symbol="BTC/USD"):
    """Multi-strategy ensemble with weighted confidence voting.

    Identical to signals.ensemble.ensemble_signal, but the sentiment
    layer calls the local Claude Code CLI rather than the Anthropic API.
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

    base_symbol = symbol.split("/")[0]
    sentiment_score, article_count = fetch_news_sentiment(base_symbol)
    details["sentiment"] = {
        "score": sentiment_score,
        "articles": article_count,
        "confirms": sentiment_confirms(sentiment_score),
    }

    buy_score = 0.0
    for name, result in details.items():
        if name == "sentiment":
            continue
        if result["signal"] == "BUY":
            buy_score += result["confidence"] * WEIGHTS[name]

    if buy_score >= CONSENSUS_THRESHOLD and details["sentiment"]["confirms"]:
        return "BUY", buy_score, details

    return "HOLD", buy_score, details
