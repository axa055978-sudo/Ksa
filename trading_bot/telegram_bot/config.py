"""
Telegram Gold Signal Bot — Configuration
"""

import os

# ============================================================
# Telegram Bot Token
# يقرأ من environment variable عشان الامان
# export TELEGRAM_BOT_TOKEN="your_token_here"
# ============================================================
TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "")

# Chat ID تبعك — البوت يرسله لك اوتوماتيك لما تضغط /start
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "")

# ============================================================
# Gold Analysis Settings
# ============================================================
SYMBOL = "GC=F"              # Gold Futures (Yahoo Finance)
SYMBOL_NAME = "XAUUSD"       # الاسم اللي يظهر بالرسائل
CHECK_INTERVAL_MIN = 15      # يتشيك كل 15 دقيقة
TIMEFRAME = "15m"            # شموع 15 دقيقة
LOOKBACK_DAYS = 10           # بيانات آخر 10 ايام

# ============================================================
# Strategy — RSI + Mean Reversion
# ============================================================
RSI_PERIOD = 14
RSI_OVERSOLD = 30
RSI_OVERBOUGHT = 70
SMA_FAST = 10
SMA_SLOW = 30

# ============================================================
# Risk Management
# ============================================================
STOP_LOSS_DOLLARS = 3.0      # وقف خسارة $3 من سعر الدخول
TAKE_PROFIT_DOLLARS = 6.0    # جني ارباح $6 من سعر الدخول
LOT_SIZE = 0.02              # حجم العقد المقترح
