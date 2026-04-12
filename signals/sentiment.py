import os
import requests
import anthropic
from dotenv import load_dotenv

load_dotenv()

# Sentiment below this threshold vetoes a BUY signal
VETO_THRESHOLD = -0.3


def _fetch_articles(symbol="BTC"):
    """Fetch recent news articles from CryptoCompare.

    Returns a list of article dicts with title and body, or empty list
    if API key is not configured or request fails.
    """
    api_key = os.getenv("CRYPTOCOMPARE_API_KEY")
    if not api_key:
        return []

    url = "https://min-api.cryptocompare.com/data/v2/news/"
    params = {"categories": symbol, "api_key": api_key}

    try:
        response = requests.get(url, params=params, timeout=10)
        response.raise_for_status()
        return response.json().get("Data", [])[:20]
    except (requests.RequestException, ValueError, KeyError):
        return []


def _analyze_with_llm(articles):
    """Analyze article sentiment using Claude Haiku.

    Sends all headlines in a single API call for cost efficiency.
    Returns a score between -1.0 and 1.0.
    """
    api_key = os.getenv("ANTHROPIC_API_KEY")
    if not api_key:
        return 0.0

    headlines = [a.get("title", "") for a in articles if a.get("title")]
    if not headlines:
        return 0.0

    headline_list = "\n".join(f"- {h}" for h in headlines)

    client = anthropic.Anthropic(api_key=api_key)
    message = client.messages.create(
        model="claude-haiku-4-5-20251001",
        max_tokens=50,
        messages=[{
            "role": "user",
            "content": (
                "You are a crypto market sentiment analyzer. "
                "Score the overall sentiment of these Bitcoin news headlines "
                "on a scale from -1.0 (very bearish) to +1.0 (very bullish). "
                "Consider context — 'rally fails' is bearish despite containing 'rally'. "
                "Respond with ONLY a single number, nothing else.\n\n"
                f"{headline_list}"
            ),
        }],
    )

    try:
        return round(float(message.content[0].text.strip()), 3)
    except (ValueError, IndexError):
        return 0.0


def fetch_news_sentiment(symbol="BTC"):
    """Fetch recent news and analyze sentiment using Claude Haiku.

    Fetches articles from CryptoCompare, then sends headlines to
    Claude Haiku for nuanced sentiment scoring. Falls back to
    neutral (0.0) if either API key is missing.

    Args:
        symbol: cryptocurrency symbol (default "BTC")

    Returns:
        (score, article_count) — sentiment score and number of articles analyzed.
    """
    articles = _fetch_articles(symbol)
    if not articles:
        return 0.0, 0

    score = _analyze_with_llm(articles)
    return score, len(articles)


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
