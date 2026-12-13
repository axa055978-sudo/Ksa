"""
Trading Bot Configuration
Alpaca Paper Trading — Mean Reversion + RSI Strategy
"""

# ============================================================
# Alpaca API — Paper Trading
# احصل على المفاتيح من: https://app.alpaca.markets/signup
# روح Paper Trading > API Keys > Generate
# ============================================================
ALPACA_API_KEY = "YOUR_API_KEY_HERE"
ALPACA_SECRET_KEY = "YOUR_SECRET_KEY_HERE"
ALPACA_BASE_URL = "https://paper-api.alpaca.markets"  # paper trading

# ============================================================
# الاسهم اللي نراقبها — اسهم قوية وسيولتها عالية
# ============================================================
WATCHLIST = [
    "AAPL",   # Apple
    "MSFT",   # Microsoft
    "GOOGL",  # Google
    "AMZN",   # Amazon
    "NVDA",   # Nvidia
    "META",   # Meta
    "TSLA",   # Tesla
    "AMD",    # AMD
    "NFLX",   # Netflix
    "JPM",    # JPMorgan
]

# ============================================================
# Strategy Parameters — اعدادات الاستراتيجية
# ============================================================
RSI_PERIOD = 14          # فترة حساب RSI
RSI_OVERSOLD = 30        # اذا RSI تحت 30 = السهم رخيص (نشتري)
RSI_OVERBOUGHT = 70      # اذا RSI فوق 70 = السهم غالي (نبيع)
SMA_FAST = 10            # المتوسط المتحرك السريع
SMA_SLOW = 30            # المتوسط المتحرك البطيء

# ============================================================
# Risk Management — ادارة المخاطر
# ============================================================
MAX_POSITION_SIZE = 0.05       # اقصى حجم صفقة = 5% من المحفظة
STOP_LOSS_PCT = 0.03           # وقف خسارة = 3%
TAKE_PROFIT_PCT = 0.06         # جني ارباح = 6%
MAX_OPEN_POSITIONS = 5         # اقصى عدد صفقات مفتوحة
MIN_CASH_RESERVE = 0.20        # نحتفظ بـ 20% كاش دايم

# ============================================================
# Bot Settings — اعدادات البوت
# ============================================================
CHECK_INTERVAL_SEC = 60        # يتشيك كل 60 ثانية
BARSET_TIMEFRAME = "1Day"      # شموع يومية للتحليل
LOOKBACK_BARS = 50             # عدد الشموع اللي نحللها
LOG_FILE = "trading_bot.log"
