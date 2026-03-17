"""
Notification module — sends alerts via Telegram.

Easily extendable: add functions for Pushover, ntfy, email, etc.
and call them from send_notification().
"""

import json
import logging
from urllib.request import Request, urlopen
from urllib.error import URLError

logger = logging.getLogger(__name__)


def _escape_markdown(text: str) -> str:
    """Escape MarkdownV2 special characters for Telegram."""
    for char in r'_[]()~`>#+\-=|{}.!':
        text = text.replace(char, f'\\{char}')
    return text


def _send_telegram(title: str, message: str, bot_token: str, chat_id: str) -> bool:
    """Send a message via Telegram Bot API."""
    if not bot_token or not chat_id:
        return False

    # Try formatted first, fall back to plain text
    for parse_mode in ('MarkdownV2', None):
        try:
            if parse_mode == 'MarkdownV2':
                text = f"*{_escape_markdown(title)}*\n\n{_escape_markdown(message)}"
            else:
                text = f"{title}\n\n{message}"

            payload = json.dumps({
                'chat_id': chat_id,
                'text': text,
                **({"parse_mode": parse_mode} if parse_mode else {}),
            }).encode('utf-8')

            req = Request(
                f"https://api.telegram.org/bot{bot_token}/sendMessage",
                data=payload,
                headers={'Content-Type': 'application/json'},
                method='POST',
            )
            with urlopen(req, timeout=15) as resp:
                if resp.status == 200:
                    logger.info("Telegram notification sent.")
                    return True
        except URLError as e:
            if parse_mode is None:  # Both attempts failed
                logger.error(f"Telegram error: {e}")
                return False
            continue  # Try plain text fallback

    return False


def send_notification(title: str, message: str, config: dict) -> bool:
    """
    Send notification via all configured channels.

    Args:
        title: Alert title/subject
        message: Alert body text
        config: Dict with 'telegram_bot_token' and 'telegram_chat_id'

    Returns:
        True if at least one notification was sent successfully.
    """
    sent = False

    # Telegram
    if config.get('telegram_bot_token') and config.get('telegram_chat_id'):
        try:
            if _send_telegram(title, message,
                              config['telegram_bot_token'],
                              config['telegram_chat_id']):
                sent = True
        except Exception as e:
            logger.error(f"Telegram error: {e}")

    # Add more channels here:
    # if config.get('pushover_token'):
    #     sent |= _send_pushover(title, message, config)

    if not sent:
        logger.warning("No notification sent! Check your .env configuration.")

    return sent
