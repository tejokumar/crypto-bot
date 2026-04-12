STARTING_BALANCE = 100.0
MAX_POSITION_USD = 20.0


def calculate_position(balance, price, has_open_position):
    """Calculate position size for a new trade.

    Rules:
    - Max 1 open position at a time
    - Max $20 per trade
    - Never exceed current balance

    Args:
        balance: current account balance in USD
        price: current BTC price in USD
        has_open_position: whether a position is already open

    Returns:
        (size_usd, size_btc) or (0, 0) if trade is not allowed
    """
    if has_open_position:
        return 0.0, 0.0

    size_usd = min(MAX_POSITION_USD, balance)
    if size_usd <= 0:
        return 0.0, 0.0

    size_btc = size_usd / price
    return size_usd, size_btc
