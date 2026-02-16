from __future__ import annotations

import logging

from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes, MessageHandler, filters

from app.catalog import CatalogService
from app.config import get_settings
from app.db import Database
from app.flow import BotFlow
from app.sheets import GoogleSheets


def setup_logging(debug: bool) -> None:
    level = logging.DEBUG if debug else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(name)s - %(message)s",
    )


def build_flow() -> BotFlow:
    settings = get_settings()
    sheets = GoogleSheets(settings.BOT_TIENDA_SHEET_ID, settings.GOOGLE_CREDENTIALS_JSON)
    catalog = CatalogService(
        sheets_client=sheets,
        sheet_tab=settings.BOT_TIENDA_SHEET_TAB,
        refresh_seconds=settings.CATALOG_REFRESH_SECONDS,
        max_results=settings.MAX_RESULTS,
    )
    db = Database(settings.DATABASE_URL)
    return BotFlow(db=db, catalog=catalog, sheets=sheets, settings=settings)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    flow: BotFlow = context.application.bot_data["flow"]
    if not update.effective_user or not update.message:
        return
    user = {
        "id": str(update.effective_user.id),
        "username": update.effective_user.username or "",
        "full_name": update.effective_user.full_name,
    }
    response = flow.handle(user, "/start")
    await update.message.reply_text(response.text, parse_mode=response.parse_mode)


async def on_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    flow: BotFlow = context.application.bot_data["flow"]
    if not update.effective_user or not update.message or not update.message.text:
        return

    user = {
        "id": str(update.effective_user.id),
        "username": update.effective_user.username or "",
        "full_name": update.effective_user.full_name,
    }

    response = flow.handle(user, update.message.text)
    await update.message.reply_text(response.text, parse_mode=response.parse_mode)


def run() -> None:
    settings = get_settings()
    setup_logging(settings.DEBUG_MODE)

    if not settings.TELEGRAM_BOT_TOKEN:
        raise RuntimeError("TELEGRAM_BOT_TOKEN no está definido.")

    flow = build_flow()
    app = Application.builder().token(settings.TELEGRAM_BOT_TOKEN).build()
    app.bot_data["flow"] = flow

    app.add_handler(CommandHandler("start", start))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_message))

    app.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    run()
