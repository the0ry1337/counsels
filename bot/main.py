"""Entry point for the Telegram bot."""

from __future__ import annotations

import logging
import os
import sys

from dotenv import load_dotenv
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, filters

from bot.handlers import cmd_start, cmd_help, handle_query

load_dotenv()

logging.basicConfig(
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)


def main() -> None:
    token = os.environ.get("TELEGRAM_BOT_TOKEN")
    if not token:
        env_keys = [k for k in os.environ if "TOKEN" in k or "BOT" in k or "TELEGRAM" in k]
        logger.error(
            "TELEGRAM_BOT_TOKEN is not set. Exiting. "
            "Related env vars found: %s. Total env vars: %d",
            env_keys or "none",
            len(os.environ),
        )
        sys.exit(1)

    app = ApplicationBuilder().token(token).build()

    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("help", cmd_help))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_query))

    logger.info("Bot started. Polling for updates...")
    app.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()
