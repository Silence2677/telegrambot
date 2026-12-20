import asyncio
import logging
import os
from dotenv import load_dotenv
from telegram import Update
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)
from parser import EXCHANGE_RATES, convert_to_kgs, parse_line

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)

load_dotenv()
TOKEN = os.getenv("BOT_TOKEN")

# Хранилище сообщений в памяти: {user_id: [msg1, msg2, ...]}
data: dict[int, list[str]] = {}


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message:
        return
    await update.message.reply_text(
        "Welcome to My First Python Bot!\n"
        "Commands:\n"
        "/start - info\n"
        "/show - show collected messages\n"
        "/rates - show exchange rates (KGS)\n"
        "/parse <text> - parse financial transactions\n"
        "/parse_saved - parse all your saved messages"
    )


async def collect_string(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.effective_user:
        return
    user_id = update.effective_user.id
    given_string = update.message.text or ""

    data.setdefault(user_id, []).append(given_string)
    await update.message.reply_text(f"Saved: {given_string}")


async def show_data(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.effective_user:
        return
    user_id = update.effective_user.id
    strings = data.get(user_id, [])

    if not strings:
        await update.message.reply_text("You have not sent any messages yet.")
        return

    result = "\n".join(strings)
    for chunk in [result[i:i + 4000] for i in range(0, len(result), 4000)]:
        await update.message.reply_text(f"Your collected strings:\n\n{chunk}")


async def rates_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message:
        return
    lines = ["=== EXCHANGE RATES (to KGS) ==="]
    for curr, rate in EXCHANGE_RATES.items():
        lines.append(f"{curr}: {rate}")
    await update.message.reply_text("\n".join(lines))


def parse_text_block(text: str) -> str:
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    total_income = 0.0
    total_outcome = 0.0
    skipped = 0
    out = ["=== PARSED TRANSACTIONS ==="]

    for i, line in enumerate(lines, start=1):
        tx = parse_line(line)
        amount = tx.get("amount")
        currency = tx.get("currency")
        tx_type = tx.get("type")
        note = tx.get("note", line)

        if amount is None or currency is None or tx_type is None:
            out.append(f"{i}. [UNKNOWN] | Note: {note}")
            skipped += 1
            continue

        kgs = convert_to_kgs(amount, currency)
        if kgs is None:
            out.append(f"{i}. [NO_RATE] | {amount:.2f} {currency} | Note: {note}")
            skipped += 1
            continue

        if tx_type == "INCOME":
            total_income += kgs
        else:
            total_outcome += kgs

        out.append(f"{i}. [{tx_type}] | {amount:.2f} {currency} ({kgs:,.2f} KGS) | {note}")

    net_balance = total_income - total_outcome
    out.append(
        f"\nTotal Income:  {total_income:,.2f} KGS"
        f"\nTotal Outcome: {total_outcome:,.2f} KGS"
        f"\nNet Balance:   {net_balance:+,.2f} KGS"
        f"\nFlagged:       {skipped}"
    )
    return "\n".join(out)


async def parse_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message:
        return
    raw = " ".join(context.args).strip()

    if not raw and update.message.reply_to_message:
        raw = (update.message.reply_to_message.text or "").strip()

    if not raw:
        await update.message.reply_text(
            "Send: /parse Received +1500 USD salary\n"
            "Or reply /parse to a message."
        )
        return

    report = parse_text_block(raw)
    for chunk in [report[i:i + 4000] for i in range(0, len(report), 4000)]:
        await update.message.reply_text(chunk)


async def parse_saved_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.effective_user:
        return
    user_id = update.effective_user.id
    strings = data.get(user_id, [])

    if not strings:
        await update.message.reply_text("You have no saved messages to parse.")
        return

    report = parse_text_block("\n".join(strings))
    for chunk in [report[i:i + 4000] for i in range(0, len(report), 4000)]:
        await update.message.reply_text(chunk)


async def clear_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.effective_user:
        return
    user_id = update.effective_user.id
    removed_count = len(data.pop(user_id, []))

    if removed_count == 0:
        await update.message.reply_text("Nothing to clear: your saved list is already empty.")
        return

    await update.message.reply_text(f"Cleared {removed_count} saved message(s).")


def main() -> None:
    if not TOKEN:
        raise ValueError("BOT_TOKEN не найден. Проверь файл .env")

    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)

    app = ApplicationBuilder().token(TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("show", show_data))
    app.add_handler(CommandHandler("rates", rates_cmd))
    app.add_handler(CommandHandler("parse", parse_cmd))
    app.add_handler(CommandHandler("parse_saved", parse_saved_cmd))
    app.add_handler(CommandHandler("clear", clear_cmd))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, collect_string))

    print("Telegram bot is running...")
    app.run_polling()


if __name__ == "__main__":
    main()