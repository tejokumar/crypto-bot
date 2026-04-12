import os
import requests
from dotenv import load_dotenv

load_dotenv()

POSITIVE_KEYWORDS = [
    "bullish", "surge", "rally", "adoption", "breakout", "upgrade",
    "approval", "partnership", "milestone", "record", "gain", "soar",
]
NEGATIVE_KEYWORDS = [
    "crash", "dump", "regulation", "decline", "hack", "ban", "lawsuit",
    "fraud", "sell-off", "bearish", "plunge", "warning",
]

# Sentiment below this threshold vetoes a BUY signal
VETO_THRESHOLD = -0.3


def fetch_news_sentiment(symbol="BTC"):
    """Fetch recent news from CryptoCompare and analyze sentiment.

    Scans headlines and bodies for positive/negative keywords.
    Returns a score between -1.0 (very negative) and +1.0 (very positive).

    Args:
        symbol: cryptocurrency symbol (default "BTC")

    Returns:
        (score, article_count) — sentiment score and number of articles analyzed.
        Returns (0.0, 0) if API key is not configured or request fails.
    """
    api_key = os.getenv("CRYPTOCOMPARE_API_KEY")
    if not api_key:
        return 0.0, 0

    url = "https://min-api.cryptocompare.com/data/v2/news/"
    params = {"categories": symbol, "api_key": api_key}

    try:
        response = requests.get(url, params=params, timeout=10)
        response.raise_for_status()
        articles = response.json().get("Data", [])
    except (requests.RequestException, ValueError, KeyError):
        return 0.0, 0

    if not articles:
        return 0.0, 0

    scores = []
    for article in articles[:20]:  # analyze up to 20 recent articles
        text = (article.get("title", "") + " " + article.get("body", "")).lower()
        pos_count = sum(1 for word in POSITIVE_KEYWORDS if word in text)
        neg_count = sum(1 for word in NEGATIVE_KEYWORDS if word in text)
        total = pos_count + neg_count
        if total > 0:
            scores.append((pos_count - neg_count) / total)

    if not scores:
        return 0.0, len(articles)

    avg_score = sum(scores) / len(scores)
    return round(avg_score, 3), len(scores)


def sentiment_confirms(sentiment_score):
    """Check if sentiment confirms or vetoes a trade.

    Sentiment is confirmatory, not predictive. A strongly negative
    sentiment vetoes a BUY signal even if technical analysis agrees.

    Args:
        sentiment_score: float between -1.0 and 1.0

    Returns:
        True if sentiment does NOT veto the trade
    """
    return sentiment_score > VETO_THRESHOLD
