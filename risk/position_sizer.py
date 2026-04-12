STARTING_BALANCE = 100.0
MAX_POSITION_USD = 20.0
MAX_OPEN_POSITIONS = 3


def calculate_position(balance, price, open_position_count, size_mult=1.0):
    """Calculate position size for a new trade.

    Rules:
    - Max 3 open positions at a time (across all symbols)
    - Max $20 per trade (adjusted by regime/RL multiplier)
    - Never exceed current balance

    Args:
        balance: current account balance in USD
        price: current asset price in USD
        open_position_count: number of currently open positions
        size_mult: regime/RL-based position size multiplier (default 1.0)

    Returns:
        (size_usd, size_asset) or (0, 0) if trade is not allowed
    """
    if open_position_count >= MAX_OPEN_POSITIONS:
        return 0.0, 0.0

    size_usd = min(MAX_POSITION_USD * size_mult, balance)
    if size_usd <= 0:
        return 0.0, 0.0

    size_asset = size_usd / price
    return size_usd, size_asset
