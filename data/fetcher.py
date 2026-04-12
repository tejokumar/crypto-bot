import ccxt
import pandas as pd
from datetime import datetime, timezone


def fetch_ohlcv(symbol="BTC/USD", timeframe="1h", limit=100):
    """Fetch OHLCV candles from Kraken via ccxt.

    Returns a pandas DataFrame with columns:
    timestamp, open, high, low, close, volume
    """
    exchange = ccxt.kraken()
    raw = exchange.fetch_ohlcv(symbol, timeframe=timeframe, limit=limit)

    df = pd.DataFrame(raw, columns=["timestamp", "open", "high", "low", "close", "volume"])
    df["timestamp"] = pd.to_datetime(df["timestamp"], unit="ms", utc=True)
    df = df.set_index("timestamp")
    return df


def get_current_price(symbol="BTC/USD"):
    """Fetch the latest ticker price from Kraken."""
    exchange = ccxt.kraken()
    ticker = exchange.fetch_ticker(symbol)
    return ticker["last"]
