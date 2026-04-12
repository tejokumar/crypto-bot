import os
import requests
from dotenv import load_dotenv

load_dotenv()


class TelegramNotifier:
    """Send trade notifications via Telegram bot API."""

    def __init__(self):
        self.token = os.getenv("TELEGRAM_BOT_TOKEN")
        self.chat_id = os.getenv("TELEGRAM_CHAT_ID")
        self.enabled = bool(self.token and self.chat_id)

    def send(self, message):
        """Send a message to the configured Telegram chat.

        Returns True if sent successfully, False otherwise.
        Silently skips if credentials are not configured.
        """
        if not self.enabled:
            return False

        url = f"https://api.telegram.org/bot{self.token}/sendMessage"
        data = {
            "chat_id": self.chat_id,
            "text": message,
            "parse_mode": "HTML",
        }
        try:
            response = requests.post(url, data=data, timeout=10)
            return response.status_code == 200
        except requests.RequestException:
            return False

    def notify_trade_opened(self, action, size_btc, price, stop_loss, regime):
        """Notify when a new position is opened."""
        msg = (
            f"<b>TRADE OPENED</b>\n"
            f"Action: {action}\n"
            f"Size: {size_btc:.6f} BTC\n"
            f"Price: ${price:,.2f}\n"
            f"Stop Loss: ${stop_loss:,.2f}\n"
            f"Regime: {regime}"
        )
        return self.send(msg)

    def notify_trade_closed(self, reason, price, pnl, balance):
        """Notify when a position is closed."""
        emoji = "+" if pnl >= 0 else ""
        msg = (
            f"<b>TRADE CLOSED</b>\n"
            f"Reason: {reason}\n"
            f"Price: ${price:,.2f}\n"
            f"PnL: {emoji}${pnl:,.2f}\n"
            f"Balance: ${balance:,.2f}"
        )
        return self.send(msg)

    def notify_circuit_breaker(self, balance, threshold):
        """Notify when circuit breaker trips."""
        msg = (
            f"<b>CIRCUIT BREAKER TRIPPED</b>\n"
            f"Balance: ${balance:,.2f}\n"
            f"Threshold: ${threshold:,.2f}\n"
            f"Trading is HALTED."
        )
        return self.send(msg)

    def notify_error(self, error_message):
        """Notify on bot errors."""
        msg = f"<b>BOT ERROR</b>\n{error_message}"
        return self.send(msg)
