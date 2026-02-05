import os
import json
import requests
from datetime import datetime
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import (
    Application, CommandHandler, CallbackQueryHandler,
    MessageHandler, ContextTypes, filters
)
import gspread
from oauth2client.service_account import ServiceAccountCredentials

# --- ENV ---
TOKEN = os.environ["BOT_TOKEN"]
WEBHOOK_URL = os.environ["WEBHOOK_URL"]

BASE_CURRENCY = "USD"
SECOND_CURRENCY = "GEL"

CATEGORIES = ["🍔 Еда", "☕ Кофе", "🚕 Такси", "🛒 Магазин", "🎮 Развлечения"]
CURRENCIES = ["USD", "EUR", "GEL"]

# --- Google creds из ENV ---
google_creds = json.loads(os.environ["GOOGLE_CREDS"])

scope = [
    "https://spreadsheets.google.com/feeds",
    "https://www.googleapis.com/auth/drive"
]
creds = ServiceAccountCredentials.from_json_keyfile_dict(
    google_creds, scope
)
client = gspread.authorize(creds)
sheet = client.open("Расходы").sheet1


def get_rates(base):
    url = f"https://api.exchangerate.host/latest?base={base}"
    return requests.get(url).json()["rates"]


# ---------- BOT ----------
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    keyboard = [[InlineKeyboardButton("➕ Расход", callback_data="add")]]
    await update.message.reply_text(
        "Добавим расход?",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )


async def add_expense(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()

    keyboard = [
        [InlineKeyboardButton(c, callback_data=f"cat:{c}")]
        for c in CATEGORIES
    ]
    await q.edit_message_text(
        "Выбери категорию:",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )


async def choose_category(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()

    context.user_data["category"] = q.data.split(":", 1)[1]

    keyboard = [
        [InlineKeyboardButton(c, callback_data=f"cur:{c}")]
        for c in CURRENCIES
    ]
    await q.edit_message_text(
        "Выбери валюту:",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )


async def choose_currency(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()

    context.user_data["currency"] = q.data.split(":", 1)[1]
    await q.edit_message_text("Введи сумму:")


async def enter_amount(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        amount = float(update.message.text.replace(",", "."))
    except ValueError:
        await update.message.reply_text("Введите число")
        return

    category = context.user_data["category"]
    currency = context.user_data["currency"]

    rates = get_rates(currency)
    usd = round(amount / rates[BASE_CURRENCY], 2)
    gel = round(amount * rates[SECOND_CURRENCY], 2)

    sheet.append_row([
        datetime.now().strftime("%Y-%m-%d"),
        category,
        amount,
        currency,
        usd,
        gel,
        ""
    ])

    context.user_data.clear()

    await update.message.reply_text(
        f"✅ {category}\n{amount} {currency}\n≈ {usd} USD | {gel} GEL"
    )


# ---------- APP ----------
def main():
    app = Application.builder().token(TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CallbackQueryHandler(add_expense, pattern="^add$"))
    app.add_handler(CallbackQueryHandler(choose_category, pattern="^cat:"))
    app.add_handler(CallbackQueryHandler(choose_currency, pattern="^cur:"))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, enter_amount))

    app.run_webhook(
        listen="0.0.0.0",
        port=8080,
        webhook_url=WEBHOOK_URL
    )


if __name__ == "__main__":
    main()
