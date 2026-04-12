STOP_LOSS_PCT = 0.03


def calculate_stop_loss(entry_price, stop_loss_pct=STOP_LOSS_PCT):
    """Calculate the stop loss price for a position.

    Args:
        entry_price: the price at which the position was opened
        stop_loss_pct: stop loss percentage (default 3%, regime may adjust)

    Returns:
        stop loss price
    """
    return entry_price * (1 - stop_loss_pct)


def is_stop_triggered(current_price, stop_loss_price):
    """Check if the stop loss has been hit.

    Args:
        current_price: latest BTC price
        stop_loss_price: the stop loss level for the position

    Returns:
        True if stop loss is triggered
    """
    return current_price <= stop_loss_price
