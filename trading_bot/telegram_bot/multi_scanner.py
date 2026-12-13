#!/usr/bin/env python3
"""
🤖 Multi-Asset Scanner — سكانر شامل لكل الاسواق
ذهب، فضة، نفط، كريبتو، فوركس، اسهم
😈 MADE BY ALPHA 😈
"""

import numpy as np
import yfinance as yf
from datetime import datetime


ASSETS = {
    # المعادن
    "GC=F":     {"name": "الذهب XAUUSD",      "cat": "🥇 معادن",    "lot": 0.02, "sl": 3.0,  "tp": 6.0},
    "SI=F":     {"name": "الفضة XAGUSD",      "cat": "🥇 معادن",    "lot": 0.05, "sl": 0.3,  "tp": 0.6},
    # النفط
    "CL=F":     {"name": "النفط WTI",          "cat": "🛢️ نفط",      "lot": 0.05, "sl": 0.5,  "tp": 1.0},
    # كريبتو
    "BTC-USD":  {"name": "بيتكوين BTC",        "cat": "₿ كريبتو",   "lot": 0.01, "sl": 500,  "tp": 1000},
    "ETH-USD":  {"name": "ايثريوم ETH",        "cat": "₿ كريبتو",   "lot": 0.1,  "sl": 50,   "tp": 100},
    # فوركس
    "EURUSD=X": {"name": "يورو/دولار EUR/USD", "cat": "💱 فوركس",   "lot": 0.05, "sl": 0.003,"tp": 0.006},
    "GBPUSD=X": {"name": "جنيه/دولار GBP/USD", "cat": "💱 فوركس",   "lot": 0.05, "sl": 0.003,"tp": 0.006},
    # اسهم امريكية
    "NVDA":     {"name": "انفيديا NVDA",       "cat": "📈 اسهم",    "lot": 1,    "sl": 3.0,  "tp": 6.0},
    "TSLA":     {"name": "تسلا TSLA",          "cat": "📈 اسهم",    "lot": 1,    "sl": 5.0,  "tp": 10.0},
    "AAPL":     {"name": "ابل AAPL",           "cat": "📈 اسهم",    "lot": 1,    "sl": 2.0,  "tp": 4.0},
    "MSFT":     {"name": "مايكروسوفت MSFT",    "cat": "📈 اسهم",    "lot": 1,    "sl": 3.0,  "tp": 6.0},
    "AMZN":     {"name": "امازون AMZN",        "cat": "📈 اسهم",    "lot": 1,    "sl": 3.0,  "tp": 6.0},
}

RSI_PERIOD = 14
RSI_OVERSOLD = 30
RSI_OVERBOUGHT = 70
SMA_FAST = 10
SMA_SLOW = 30
MACD_FAST = 12
MACD_SLOW = 26
MACD_SIGNAL = 9
BB_PERIOD = 20
BB_STD = 2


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
    return float(np.mean(closes[-period:]))


def compute_macd(closes):
    if len(closes) < MACD_SLOW + MACD_SIGNAL:
        return 0, 0, 0
    ema_fast = _ema(closes, MACD_FAST)
    ema_slow = _ema(closes, MACD_SLOW)
    macd_line = ema_fast - ema_slow
    signal_line = _ema(macd_line[-(MACD_SIGNAL + 10):], MACD_SIGNAL) if len(macd_line) > MACD_SIGNAL else np.array([0])
    histogram = macd_line[-1] - signal_line[-1] if len(signal_line) > 0 else 0
    return float(macd_line[-1]), float(signal_line[-1]), float(histogram)


def _ema(data, period):
    arr = np.array(data, dtype=float)
    if len(arr) < period:
        return arr
    multiplier = 2.0 / (period + 1)
    ema = np.zeros(len(arr))
    ema[period - 1] = np.mean(arr[:period])
    for i in range(period, len(arr)):
        ema[i] = (arr[i] - ema[i - 1]) * multiplier + ema[i - 1]
    return ema[period - 1:]


def compute_bollinger(closes, period=20, std_dev=2):
    if len(closes) < period:
        return 0, 0, 0
    sma = np.mean(closes[-period:])
    std = np.std(closes[-period:])
    upper = sma + std_dev * std
    lower = sma - std_dev * std
    return float(upper), float(sma), float(lower)


def analyze_asset(symbol):
    try:
        ticker = yf.Ticker(symbol)
        df = ticker.history(period="10d", interval="15m")
        if df.empty or len(df) < SMA_SLOW + 5:
            df = ticker.history(period="1mo", interval="1h")
        if df.empty or len(df) < SMA_SLOW + 5:
            return None

        closes = df["Close"].values.astype(float)
        price = float(closes[-1])
        rsi = compute_rsi(closes, RSI_PERIOD)
        sma_fast = compute_sma(closes, SMA_FAST)
        sma_slow = compute_sma(closes, SMA_SLOW)
        macd_val, macd_sig, macd_hist = compute_macd(closes)
        bb_upper, bb_mid, bb_lower = compute_bollinger(closes, BB_PERIOD, BB_STD)

        prev_sma_fast = compute_sma(closes[:-1], SMA_FAST)
        prev_sma_slow = compute_sma(closes[:-1], SMA_SLOW)

        high_24h = float(df["High"].tail(96).max())
        low_24h = float(df["Low"].tail(96).min())

        signals = []
        action = "HOLD"
        strength = 0

        # 1. RSI
        if rsi < RSI_OVERSOLD:
            signals.append("📉 RSI تشبع بيعي")
            strength += 2
            action = "BUY"
        elif rsi > RSI_OVERBOUGHT:
            signals.append("📈 RSI تشبع شرائي")
            strength += 2
            action = "SELL"

        # 2. SMA Crossover
        if prev_sma_fast <= prev_sma_slow and sma_fast > sma_slow:
            signals.append("✨ تقاطع ذهبي (SMA)")
            strength += 2
            if action == "HOLD":
                action = "BUY"
        elif prev_sma_fast >= prev_sma_slow and sma_fast < sma_slow:
            signals.append("💀 تقاطع الموت (SMA)")
            strength += 2
            if action == "HOLD":
                action = "SELL"
        elif sma_fast > sma_slow:
            signals.append("📊 ترند صاعد")
            strength += 1
        else:
            signals.append("📊 ترند نازل")
            strength += 1

        # 3. MACD
        if macd_hist > 0 and macd_val > macd_sig:
            signals.append("📊 MACD ايجابي")
            if action == "HOLD":
                action = "BUY"
            if action == "BUY":
                strength += 1
        elif macd_hist < 0 and macd_val < macd_sig:
            signals.append("📊 MACD سلبي")
            if action == "HOLD":
                action = "SELL"
            if action == "SELL":
                strength += 1

        # 4. Bollinger Bands
        if price <= bb_lower:
            signals.append("📉 السعر عند بولنجر السفلي")
            if action == "HOLD":
                action = "BUY"
            if action == "BUY":
                strength += 1
        elif price >= bb_upper:
            signals.append("📈 السعر عند بولنجر العلوي")
            if action == "HOLD":
                action = "SELL"
            if action == "SELL":
                strength += 1

        if action == "HOLD":
            strength = 0

        if strength >= 5:
            strength_txt = "قوية جدا 🔥🔥🔥🔥"
        elif strength >= 4:
            strength_txt = "قوية 🔥🔥🔥"
        elif strength >= 3:
            strength_txt = "متوسطة 🔥🔥"
        elif strength >= 2:
            strength_txt = "ضعيفة 🔥"
        else:
            strength_txt = ""

        return {
            "symbol": symbol,
            "action": action,
            "price": price,
            "rsi": round(rsi, 1),
            "sma_fast": round(sma_fast, 4),
            "sma_slow": round(sma_slow, 4),
            "macd": round(macd_val, 4),
            "macd_signal": round(macd_sig, 4),
            "macd_hist": round(macd_hist, 4),
            "bb_upper": round(bb_upper, 4),
            "bb_lower": round(bb_lower, 4),
            "high_24h": round(high_24h, 4),
            "low_24h": round(low_24h, 4),
            "strength": strength,
            "strength_txt": strength_txt,
            "signals": signals,
        }
    except Exception as e:
        print(f"❌ خطأ تحليل {symbol}: {e}")
        return None


def scan_all():
    results = {"BUY": [], "SELL": [], "HOLD": []}
    for symbol in ASSETS:
        data = analyze_asset(symbol)
        if data:
            info = ASSETS[symbol]
            data["info"] = info
            results[data["action"]].append(data)
    results["BUY"].sort(key=lambda x: x["strength"], reverse=True)
    results["SELL"].sort(key=lambda x: x["strength"], reverse=True)
    return results


def format_signal_msg(data):
    info = data["info"]
    action = data["action"]
    price = data["price"]
    emoji = "🟢" if action == "BUY" else "🔴"
    action_ar = "شراء" if action == "BUY" else "بيع"
    direction = "⬆️" if action == "BUY" else "⬇️"

    if action == "BUY":
        sl = round(price - info["sl"], 4)
        tp = round(price + info["tp"], 4)
    else:
        sl = round(price + info["sl"], 4)
        tp = round(price - info["tp"], 4)

    signals_txt = "\n".join(f"  {s}" for s in data["signals"])
    now = datetime.now().strftime("%Y-%m-%d %H:%M")

    is_big = price > 100
    fmt = ",.2f" if is_big else ",.4f"

    return (
        f"{emoji} <b>اشارة {action_ar} — {info['name']}</b> {direction}\n"
        f"━━━━━━━━━━━━━━━━━━━━━\n"
        f"💰 سعر الدخول: <b>${price:{fmt}}</b>\n"
        f"🛑 وقف الخسارة: ${sl:{fmt}}\n"
        f"🎯 جني الارباح: ${tp:{fmt}}\n"
        f"📏 حجم العقد: {info['lot']}\n\n"
        f"💪 القوة: {data['strength_txt']}\n"
        f"📊 RSI: {data['rsi']}\n\n"
        f"💡 الاسباب:\n{signals_txt}\n"
        f"━━━━━━━━━━━━━━━━━━━━━\n"
    )


def format_full_report(results):
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    parts = [f"🤖 <b>سكانر الاسواق الشامل</b>\n⏰ {now}\n"]

    if results["BUY"]:
        parts.append("\n🟢 <b>اشارات شراء:</b>\n")
        for d in results["BUY"]:
            parts.append(format_signal_msg(d))

    if results["SELL"]:
        parts.append("\n🔴 <b>اشارات بيع:</b>\n")
        for d in results["SELL"]:
            parts.append(format_signal_msg(d))

    if not results["BUY"] and not results["SELL"]:
        parts.append("\n⏸️ <b>لا اشارات حاليا — كل الاسواق هادية</b>\n")

    hold_names = [ASSETS[d["symbol"]]["name"] for d in results["HOLD"]]
    if hold_names:
        parts.append(f"\n⏸️ هادي: {' | '.join(hold_names)}\n")

    parts.append(f"\n😈 MADE BY ALPHA | 🤖 GoldScalper Pro")
    return "\n".join(parts)


def format_market_summary(results):
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    lines = [f"📊 <b>ملخص الاسواق</b> — {now}\n"]

    all_data = results["BUY"] + results["SELL"] + results["HOLD"]
    by_cat = {}
    for d in all_data:
        cat = d["info"]["cat"]
        if cat not in by_cat:
            by_cat[cat] = []
        by_cat[cat].append(d)

    for cat, items in by_cat.items():
        lines.append(f"\n<b>{cat}</b>")
        for d in items:
            price = d["price"]
            rsi = d["rsi"]
            fmt = ",.2f" if price > 100 else ",.4f"
            action_emoji = "🟢" if d["action"] == "BUY" else "🔴" if d["action"] == "SELL" else "⚪"
            lines.append(f"  {action_emoji} {d['info']['name']}: ${price:{fmt}} | RSI: {rsi}")

    buy_count = len(results["BUY"])
    sell_count = len(results["SELL"])
    lines.append(f"\n📊 شراء: {buy_count} | بيع: {sell_count} | هادي: {len(results['HOLD'])}")
    lines.append(f"🤖 GoldScalper Pro | 😈 MADE BY ALPHA")
    return "\n".join(lines)
