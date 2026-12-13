"""
Gold Price Analyzer — RSI + Mean Reversion
يحلل اسعار الذهب ويعطي اشارات تداول
"""

import numpy as np
from dataclasses import dataclass
from datetime import datetime
import yfinance as yf

from config import (
    SYMBOL, SYMBOL_NAME, TIMEFRAME, LOOKBACK_DAYS,
    RSI_PERIOD, RSI_OVERSOLD, RSI_OVERBOUGHT,
    SMA_FAST, SMA_SLOW, STOP_LOSS_DOLLARS, TAKE_PROFIT_DOLLARS, LOT_SIZE
)


@dataclass
class GoldSignal:
    action: str          # BUY / SELL / HOLD
    price: float
    stop_loss: float
    take_profit: float
    rsi: float
    sma_fast: float
    sma_slow: float
    strength: str        # قوية / متوسطة / ضعيفة
    reason: str
    lot_size: float
    timestamp: str


def compute_rsi(closes, period=14):
    if len(closes) < period + 1:
        return 50.0
    deltas = np.diff(closes)
    gains = np.where(deltas > 0, deltas, 0.0)
    losses = np.where(deltas < 0, -deltas, 0.0)
    avg_gain = np.mean(gains[-period:])
    avg_loss = np.mean(losses[-period:])
    if avg_loss == 0:
        return 100.0
    rs = avg_gain / avg_loss
    return 100.0 - (100.0 / (1.0 + rs))


def compute_sma(closes, period):
    if len(closes) < period:
        return closes[-1] if len(closes) > 0 else 0.0
    return np.mean(closes[-period:])


def get_gold_data():
    ticker = yf.Ticker(SYMBOL)
    df = ticker.history(period=f"{LOOKBACK_DAYS}d", interval=TIMEFRAME)
    if df.empty:
        df = ticker.history(period="1mo", interval="1h")
    return df


def analyze_gold() -> GoldSignal:
    now = datetime.now().strftime("%Y-%m-%d %H:%M")

    try:
        df = get_gold_data()
    except Exception as e:
        return GoldSignal(
            action="ERROR", price=0, stop_loss=0, take_profit=0,
            rsi=0, sma_fast=0, sma_slow=0, strength="",
            reason=f"خطأ بجلب البيانات: {e}",
            lot_size=0, timestamp=now
        )

    if df.empty or len(df) < SMA_SLOW + 5:
        return GoldSignal(
            action="HOLD", price=0, stop_loss=0, take_profit=0,
            rsi=50, sma_fast=0, sma_slow=0, strength="",
            reason="بيانات غير كافية",
            lot_size=0, timestamp=now
        )

    closes = df["Close"].values.astype(float)
    price = float(closes[-1])
    high = float(df["High"].values[-1])
    low = float(df["Low"].values[-1])

    rsi = compute_rsi(closes, RSI_PERIOD)
    sma_fast = compute_sma(closes, SMA_FAST)
    sma_slow = compute_sma(closes, SMA_SLOW)

    # Previous SMA values for crossover detection
    prev_sma_fast = compute_sma(closes[:-1], SMA_FAST)
    prev_sma_slow = compute_sma(closes[:-1], SMA_SLOW)

    action = "HOLD"
    strength = ""
    reason = ""
    sl = 0.0
    tp = 0.0

    # === BUY SIGNALS ===
    if rsi < RSI_OVERSOLD:
        if sma_fast > sma_slow:
            action = "BUY"
            strength = "قوية 🔥🔥🔥"
            reason = f"RSI={rsi:.1f} تشبع بيعي + ترند صاعد"
        elif price > sma_slow:
            action = "BUY"
            strength = "متوسطة 🔥🔥"
            reason = f"RSI={rsi:.1f} تشبع بيعي + السعر فوق المتوسط"
        else:
            action = "BUY"
            strength = "ضعيفة 🔥"
            reason = f"RSI={rsi:.1f} تشبع بيعي بس الترند نازل — حذر"

    # === SELL SIGNALS ===
    elif rsi > RSI_OVERBOUGHT:
        if sma_fast < sma_slow:
            action = "SELL"
            strength = "قوية 🔥🔥🔥"
            reason = f"RSI={rsi:.1f} تشبع شرائي + ترند نازل"
        elif price < sma_slow:
            action = "SELL"
            strength = "متوسطة 🔥🔥"
            reason = f"RSI={rsi:.1f} تشبع شرائي"
        else:
            action = "SELL"
            strength = "ضعيفة 🔥"
            reason = f"RSI={rsi:.1f} تشبع شرائي بس الترند صاعد — حذر"

    # === CROSSOVER SIGNALS ===
    elif prev_sma_fast <= prev_sma_slow and sma_fast > sma_slow:
        action = "BUY"
        strength = "متوسطة 🔥🔥"
        reason = "تقاطع ذهبي — المتوسط السريع قطع البطيء صعودا"

    elif prev_sma_fast >= prev_sma_slow and sma_fast < sma_slow:
        action = "SELL"
        strength = "متوسطة 🔥🔥"
        reason = "تقاطع الموت — المتوسط السريع قطع البطيء نزولا"

    # Calculate SL/TP
    if action == "BUY":
        sl = round(price - STOP_LOSS_DOLLARS, 2)
        tp = round(price + TAKE_PROFIT_DOLLARS, 2)
    elif action == "SELL":
        sl = round(price + STOP_LOSS_DOLLARS, 2)
        tp = round(price - TAKE_PROFIT_DOLLARS, 2)

    if action == "HOLD":
        reason = f"RSI={rsi:.1f} — السوق هادي، لا اشارة واضحة"

    return GoldSignal(
        action=action,
        price=round(price, 2),
        stop_loss=sl,
        take_profit=tp,
        rsi=round(rsi, 1),
        sma_fast=round(sma_fast, 2),
        sma_slow=round(sma_slow, 2),
        strength=strength,
        reason=reason,
        lot_size=LOT_SIZE,
        timestamp=now
    )


def format_signal_message(signal: GoldSignal) -> str:
    if signal.action == "ERROR":
        return f"❌ {signal.reason}"

    if signal.action == "HOLD":
        return (
            f"📊 تحليل {SYMBOL_NAME} — {signal.timestamp}\n"
            f"━━━━━━━━━━━━━━━━━━━━━\n"
            f"⏸️ لا توجد اشارة حاليا\n\n"
            f"💰 السعر: ${signal.price:,.2f}\n"
            f"📈 RSI: {signal.rsi}\n"
            f"📊 SMA السريع: ${signal.sma_fast:,.2f}\n"
            f"📊 SMA البطيء: ${signal.sma_slow:,.2f}\n\n"
            f"💡 {signal.reason}\n"
            f"━━━━━━━━━━━━━━━━━━━━━\n"
            f"🤖 GoldScalper Alpha"
        )

    emoji = "🟢" if signal.action == "BUY" else "🔴"
    action_ar = "شراء" if signal.action == "BUY" else "بيع"
    direction = "⬆️" if signal.action == "BUY" else "⬇️"

    return (
        f"{emoji} اشارة {action_ar} {SYMBOL_NAME} {direction}\n"
        f"━━━━━━━━━━━━━━━━━━━━━\n"
        f"⏰ {signal.timestamp}\n"
        f"💪 القوة: {signal.strength}\n\n"
        f"💰 سعر الدخول: ${signal.price:,.2f}\n"
        f"🛑 وقف الخسارة: ${signal.stop_loss:,.2f}\n"
        f"🎯 جني الارباح: ${signal.take_profit:,.2f}\n"
        f"📏 حجم العقد: {signal.lot_size}\n\n"
        f"📈 RSI: {signal.rsi}\n"
        f"📊 SMA({SMA_FAST}): ${signal.sma_fast:,.2f}\n"
        f"📊 SMA({SMA_SLOW}): ${signal.sma_slow:,.2f}\n\n"
        f"💡 السبب: {signal.reason}\n"
        f"━━━━━━━━━━━━━━━━━━━━━\n"
        f"🤖 GoldScalper Alpha | 😈 MADE BY ALPHA"
    )


def get_market_summary() -> str:
    try:
        df = get_gold_data()
        if df.empty:
            return "❌ ما قدرت اجلب البيانات"

        closes = df["Close"].values.astype(float)
        price = float(closes[-1])
        prev_price = float(closes[-2]) if len(closes) > 1 else price
        change = price - prev_price
        change_pct = (change / prev_price) * 100

        high_24h = float(df["High"].tail(96).max())   # ~24h on 15m
        low_24h = float(df["Low"].tail(96).min())

        rsi = compute_rsi(closes, RSI_PERIOD)
        sma_fast = compute_sma(closes, SMA_FAST)
        sma_slow = compute_sma(closes, SMA_SLOW)

        trend = "صاعد 📈" if sma_fast > sma_slow else "نازل 📉"
        rsi_status = "تشبع شرائي ⚠️" if rsi > 70 else "تشبع بيعي ⚠️" if rsi < 30 else "طبيعي ✅"
        emoji = "🟢" if change >= 0 else "🔴"

        return (
            f"📊 ملخص سوق الذهب {SYMBOL_NAME}\n"
            f"━━━━━━━━━━━━━━━━━━━━━\n"
            f"{emoji} السعر: ${price:,.2f} ({change:+.2f} | {change_pct:+.2f}%)\n"
            f"📈 اعلى سعر (24س): ${high_24h:,.2f}\n"
            f"📉 ادنى سعر (24س): ${low_24h:,.2f}\n\n"
            f"📊 RSI({RSI_PERIOD}): {rsi:.1f} — {rsi_status}\n"
            f"📊 SMA({SMA_FAST}): ${sma_fast:,.2f}\n"
            f"📊 SMA({SMA_SLOW}): ${sma_slow:,.2f}\n"
            f"📊 الترند: {trend}\n"
            f"━━━━━━━━━━━━━━━━━━━━━\n"
            f"🤖 GoldScalper Alpha"
        )
    except Exception as e:
        return f"❌ خطأ: {e}"
