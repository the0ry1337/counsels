"""Telegram bot handlers."""

from __future__ import annotations

import logging

from telegram import Update
from telegram.ext import ContextTypes

from bot.formatters import format_company_report
from services import company_search

logger = logging.getLogger(__name__)


async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(
        "🏢 *Бот проверки китайских компаний*\n\n"
        "Отправьте мне:\n"
        "• Название компании \\(на китайском или английском\\)\n"
        "• Или 统一社会信用代码 \\(USCC\\) — регистрационный номер\n\n"
        "Я проверю компанию по открытым базам данных и предоставлю:\n"
        "📌 Основную информацию\n"
        "👥 Учредителей и акционеров\n"
        "👔 Директоров и руководство\n"
        "⚖️ Судебные дела\n"
        "💰 Оценку потенциала взыскания\n\n"
        "Источники данных: GSXT, OpenCorporates, "
        "Credit China, судебные базы КНР\\.",
        parse_mode="MarkdownV2",
    )


async def cmd_help(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(
        "ℹ️ *Справка*\n\n"
        "*Команды:*\n"
        "/start — Начать работу\n"
        "/help — Эта справка\n\n"
        "*Как искать:*\n"
        "Просто отправьте название компании или её "
        "регистрационный номер \\(USCC\\)\\.\n\n"
        "*Примеры:*\n"
        "`华为技术有限公司`\n"
        "`Huawei Technologies`\n"
        "`91440300708461136T`\n\n"
        "⚠️ _Данные получены из открытых источников\\. "
        "Бот использует бесплатные API и может не находить "
        "всю информацию по каждой компании\\._",
        parse_mode="MarkdownV2",
    )


async def handle_query(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle any text message as a company search query."""
    query = update.message.text.strip()
    if not query or len(query) < 2:
        await update.message.reply_text(
            "Пожалуйста, введите название компании или USCC (минимум 2 символа)."
        )
        return

    # Send "searching..." indicator
    status_msg = await update.message.reply_text(
        f"🔍 Ищу информацию о `{_esc_md2(query)}`\\.\\.\\.\n"
        "Это может занять несколько секунд\\.",
        parse_mode="MarkdownV2",
    )

    try:
        result = await company_search.search(query)
        report = format_company_report(result)

        # Split long messages (Telegram limit: 4096 chars)
        for chunk in _split_message(report, 4000):
            await update.message.reply_text(
                chunk,
                parse_mode="MarkdownV2",
            )

        # Delete the "searching" message after successful reply
        await status_msg.delete()

    except Exception:
        logger.exception("Error searching for %s", query)
        try:
            await status_msg.edit_text(
                "❌ Произошла ошибка при поиске. Попробуйте позже."
            )
        except Exception:
            await update.message.reply_text(
                "❌ Произошла ошибка при поиске. Попробуйте позже."
            )


def _split_message(text: str, max_len: int) -> list[str]:
    """Split a message into chunks respecting newline boundaries."""
    if len(text) <= max_len:
        return [text]
    chunks = []
    while text:
        if len(text) <= max_len:
            chunks.append(text)
            break
        # Find a good split point
        split_at = text.rfind("\n", 0, max_len)
        if split_at == -1:
            split_at = max_len
        chunks.append(text[:split_at])
        text = text[split_at:].lstrip("\n")
    return chunks


def _esc_md2(text: str) -> str:
    special = r"_[]()~`>#+-=|{}.!"
    return "".join(f"\\{c}" if c in special else c for c in text)
