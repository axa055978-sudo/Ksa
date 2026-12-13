#!/usr/bin/env python3
"""
🤖 GoldScalper Alpha — Telegram Signal Bot
بوت تيليقرام يرسلك اشارات تداول الذهب XAUUSD
😈 MADE BY ALPHA 😈
"""

import logging
import asyncio
from datetime import datetime

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application, CommandHandler, CallbackQueryHandler, ContextTypes
)

from config import TELEGRAM_BOT_TOKEN, CHECK_INTERVAL_MIN, SYMBOL_NAME
from analyzer import analyze_gold, format_signal_message, get_market_summary

logging.basicConfig(
    format="%(asctime)s [%(levelname)s] %(message)s",
    level=logging.INFO
)
log = logging.getLogger("GoldBot")

subscribers = set()
last_signal_action = None


# ==============================================================
# /start — بداية البوت
# ==============================================================
async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    subscribers.add(chat_id)
    log.info(f"مشترك جديد: {chat_id}")

    keyboard = [
        [
            InlineKeyboardButton("📊 اشارة الحين", callback_data="signal"),
            InlineKeyboardButton("💰 سعر الذهب", callback_data="price"),
        ],
        [
            InlineKeyboardButton("📈 ملخص السوق", callback_data="summary"),
            InlineKeyboardButton("⚙️ الاعدادات", callback_data="settings"),
        ],
        [
            InlineKeyboardButton("🔔 تفعيل الاشعارات", callback_data="subscribe"),
        ]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)

    await update.message.reply_text(
        f"🤖 مرحبا! انا GoldScalper Alpha\n"
        f"━━━━━━━━━━━━━━━━━━━━━\n"
        f"بوت اشارات تداول الذهب {SYMBOL_NAME}\n\n"
        f"📊 استراتيجية: RSI + Mean Reversion\n"
        f"⏰ تحليل كل {CHECK_INTERVAL_MIN} دقيقة\n"
        f"🔔 اشعارات فورية عند اي اشارة\n\n"
        f"🆔 Chat ID تبعك: `{chat_id}`\n\n"
        f"😈 MADE BY ALPHA 😈",
        reply_markup=reply_markup,
        parse_mode="Markdown"
    )


# ==============================================================
# /signal — اشارة حالية
# ==============================================================
async def cmd_signal(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = await update.message.reply_text("🔍 جاري التحليل...")
    signal = analyze_gold()
    text = format_signal_message(signal)
    await msg.edit_text(text)


# ==============================================================
# /price — سعر الذهب
# ==============================================================
async def cmd_price(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = await update.message.reply_text("💰 جاري جلب السعر...")
    text = get_market_summary()
    await msg.edit_text(text)


# ==============================================================
# /summary — ملخص السوق
# ==============================================================
async def cmd_summary(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = await update.message.reply_text("📊 جاري تحليل السوق...")
    text = get_market_summary()
    await msg.edit_text(text)


# ==============================================================
# /subscribe — تفعيل الاشعارات التلقائية
# ==============================================================
async def cmd_subscribe(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    subscribers.add(chat_id)
    await update.message.reply_text(
        "🔔 تم تفعيل الاشعارات!\n"
        "بيوصلك تنبيه فوري لما تطلع اشارة شراء او بيع\n\n"
        f"⏰ التحليل كل {CHECK_INTERVAL_MIN} دقيقة"
    )


# ==============================================================
# /unsubscribe — ايقاف الاشعارات
# ==============================================================
async def cmd_unsubscribe(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    subscribers.discard(chat_id)
    await update.message.reply_text("🔕 تم ايقاف الاشعارات")


# ==============================================================
# /help — المساعدة
# ==============================================================
async def cmd_help(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "🤖 الاوامر المتاحة:\n"
        "━━━━━━━━━━━━━━━━━━━━━\n"
        "/start — بدء البوت\n"
        "/signal — اشارة التداول الحالية\n"
        "/price — سعر الذهب الحالي\n"
        "/summary — ملخص السوق\n"
        "/subscribe — تفعيل الاشعارات\n"
        "/unsubscribe — ايقاف الاشعارات\n"
        "/help — المساعدة\n"
        "━━━━━━━━━━━━━━━━━━━━━\n"
        "😈 MADE BY ALPHA"
    )


# ==============================================================
# Callback handler — الازرار
# ==============================================================
async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    if query.data == "signal":
        signal = analyze_gold()
        text = format_signal_message(signal)
        await query.message.reply_text(text)

    elif query.data == "price" or query.data == "summary":
        text = get_market_summary()
        await query.message.reply_text(text)

    elif query.data == "subscribe":
        chat_id = query.message.chat_id
        subscribers.add(chat_id)
        await query.message.reply_text(
            "🔔 تم تفعيل الاشعارات!\n"
            f"⏰ بتشيك كل {CHECK_INTERVAL_MIN} دقيقة"
        )

    elif query.data == "settings":
        await query.message.reply_text(
            "⚙️ اعدادات البوت:\n"
            "━━━━━━━━━━━━━━━━━━━━━\n"
            f"📊 الزوج: {SYMBOL_NAME}\n"
            f"⏰ فترة التحليل: {CHECK_INTERVAL_MIN} دقيقة\n"
            f"📈 RSI فترة: 14\n"
            f"📈 RSI شراء: < 30\n"
            f"📉 RSI بيع: > 70\n"
            f"📏 SMA سريع: 10\n"
            f"📏 SMA بطيء: 30\n"
            f"🛑 وقف خسارة: $3\n"
            f"🎯 جني ارباح: $6\n"
            f"📏 حجم العقد: 0.02\n"
            "━━━━━━━━━━━━━━━━━━━━━"
        )


# ==============================================================
# Auto Signal Checker — فحص تلقائي وارسال اشارات
# ==============================================================
async def auto_check_signals(context: ContextTypes.DEFAULT_TYPE):
    global last_signal_action

    if not subscribers:
        return

    try:
        signal = analyze_gold()

        if signal.action in ("BUY", "SELL") and signal.action != last_signal_action:
            last_signal_action = signal.action
            text = format_signal_message(signal)

            for chat_id in subscribers.copy():
                try:
                    await context.bot.send_message(
                        chat_id=chat_id,
                        text=f"🚨 اشارة جديدة!\n\n{text}"
                    )
                    log.info(f"اشارة {signal.action} ارسلت لـ {chat_id}")
                except Exception as e:
                    log.error(f"فشل الارسال لـ {chat_id}: {e}")
                    subscribers.discard(chat_id)

        elif signal.action == "HOLD":
            last_signal_action = None

    except Exception as e:
        log.error(f"خطأ بالفحص التلقائي: {e}")


# ==============================================================
# Main — تشغيل البوت
# ==============================================================
def main():
    print("""
╔══════════════════════════════════════════════╗
║  🤖 GoldScalper Alpha — Telegram Bot         ║
║  📊 Gold XAUUSD Signal Bot                   ║
║  😈 MADE BY ALPHA 😈                         ║
╚══════════════════════════════════════════════╝
    """)

    if TELEGRAM_BOT_TOKEN == "YOUR_BOT_TOKEN_HERE":
        print("❌ لازم تحط التوكن من @BotFather!")
        print("   افتح config.py وغير TELEGRAM_BOT_TOKEN")
        return

    app = Application.builder().token(TELEGRAM_BOT_TOKEN).build()

    # الاوامر
    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("signal", cmd_signal))
    app.add_handler(CommandHandler("price", cmd_price))
    app.add_handler(CommandHandler("summary", cmd_summary))
    app.add_handler(CommandHandler("subscribe", cmd_subscribe))
    app.add_handler(CommandHandler("unsubscribe", cmd_unsubscribe))
    app.add_handler(CommandHandler("help", cmd_help))
    app.add_handler(CallbackQueryHandler(button_handler))

    # فحص تلقائي كل X دقيقة
    job_queue = app.job_queue
    job_queue.run_repeating(
        auto_check_signals,
        interval=CHECK_INTERVAL_MIN * 60,
        first=30
    )

    log.info("🚀 البوت شغال!")
    log.info(f"⏰ يتشيك كل {CHECK_INTERVAL_MIN} دقيقة")
    app.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()
