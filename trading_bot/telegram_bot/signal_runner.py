#!/usr/bin/env python3
"""
🤖 Gold Signal Runner — يشتغل من GitHub Actions
يتشيك على الذهب ويرسل اشارة لتيليقرام اذا فيه فرصة
😈 MADE BY ALPHA 😈
"""

import os
import sys
import json
import requests
import numpy as np
from datetime import datetime
import yfinance as yf
from auto_trader import execute_trade, has_open_position, get_account_info, close_all

# ============================================================
# Configuration
# ============================================================
TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "")
SYMBOL = "GC=F"
SYMBOL_NAME = "XAUUSD"

RSI_PERIOD = 14
RSI_OVERSOLD = 30
RSI_OVERBOUGHT = 70
SMA_FAST = 10
SMA_SLOW = 30
STOP_LOSS = 3.0
TAKE_PROFIT = 6.0
LOT_SIZE = 0.02

STATE_FILE = os.environ.get("GITHUB_WORKSPACE", ".") + "/signal_state.json"


# ============================================================
# Indicators
# ============================================================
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


# ============================================================
# Get Gold Data
# ============================================================
def get_gold_data():
    ticker = yf.Ticker(SYMBOL)
    df = ticker.history(period="10d", interval="15m")
    if df.empty:
        df = ticker.history(period="1mo", interval="1h")
    return df


# ============================================================
# Analyze
# ============================================================
def analyze():
    df = get_gold_data()
    if df.empty or len(df) < SMA_SLOW + 5:
        return None

    closes = df["Close"].values.astype(float)
    price = float(closes[-1])
    rsi = compute_rsi(closes, RSI_PERIOD)
    sma_fast = compute_sma(closes, SMA_FAST)
    sma_slow = compute_sma(closes, SMA_SLOW)

    prev_sma_fast = compute_sma(closes[:-1], SMA_FAST)
    prev_sma_slow = compute_sma(closes[:-1], SMA_SLOW)

    high_24h = float(df["High"].tail(96).max())
    low_24h = float(df["Low"].tail(96).min())

    action = "HOLD"
    strength = ""
    reason = ""

    if rsi < RSI_OVERSOLD:
        if sma_fast > sma_slow:
            action, strength = "BUY", "قوية 🔥🔥🔥"
            reason = f"RSI={rsi:.1f} تشبع بيعي + ترند صاعد"
        elif price > sma_slow:
            action, strength = "BUY", "متوسطة 🔥🔥"
            reason = f"RSI={rsi:.1f} تشبع بيعي + السعر فوق المتوسط"
        else:
            action, strength = "BUY", "ضعيفة 🔥"
            reason = f"RSI={rsi:.1f} تشبع بيعي — الترند نازل حذر"

    elif rsi > RSI_OVERBOUGHT:
        if sma_fast < sma_slow:
            action, strength = "SELL", "قوية 🔥🔥🔥"
            reason = f"RSI={rsi:.1f} تشبع شرائي + ترند نازل"
        else:
            action, strength = "SELL", "متوسطة 🔥🔥"
            reason = f"RSI={rsi:.1f} تشبع شرائي"

    elif prev_sma_fast <= prev_sma_slow and sma_fast > sma_slow:
        action, strength = "BUY", "متوسطة 🔥🔥"
        reason = "تقاطع ذهبي — SMA السريع قطع البطيء صعودا"

    elif prev_sma_fast >= prev_sma_slow and sma_fast < sma_slow:
        action, strength = "SELL", "متوسطة 🔥🔥"
        reason = "تقاطع الموت — SMA السريع قطع البطيء نزولا"

    return {
        "action": action,
        "price": price,
        "rsi": round(rsi, 1),
        "sma_fast": round(sma_fast, 2),
        "sma_slow": round(sma_slow, 2),
        "high_24h": round(high_24h, 2),
        "low_24h": round(low_24h, 2),
        "strength": strength,
        "reason": reason,
    }


# ============================================================
# Send Telegram Message
# ============================================================
def send_telegram(text):
    token = TELEGRAM_BOT_TOKEN.strip()
    chat_id = TELEGRAM_CHAT_ID.strip()

    if not token or not chat_id:
        print("❌ Token او Chat ID ناقص!")
        return False

    print(f"🔑 Token length: {len(token)}, starts with: {token[:4]}..., Chat ID: {chat_id}")

    url = f"https://api.telegram.org/bot{token}/sendMessage"
    data = {"chat_id": chat_id, "text": text, "parse_mode": "HTML"}

    try:
        r = requests.post(url, json=data, timeout=10)
        if r.ok:
            print("✅ تم ارسال الرسالة!")
            return True
        print(f"❌ فشل الارسال: {r.text}")
        return False
    except Exception as e:
        print(f"❌ خطأ: {e}")
        return False


# ============================================================
# State Management — نتذكر آخر اشارة عشان ما نكرر
# ============================================================
def load_last_signal():
    try:
        if os.path.exists(STATE_FILE):
            with open(STATE_FILE) as f:
                return json.load(f).get("last_action", "")
    except Exception:
        pass
    return ""


def save_last_signal(action):
    try:
        with open(STATE_FILE, "w") as f:
            json.dump({"last_action": action, "timestamp": datetime.now().isoformat()}, f)
    except Exception:
        pass


# ============================================================
# Format Message
# ============================================================
def format_signal(data):
    action = data["action"]
    price = data["price"]
    emoji = "🟢" if action == "BUY" else "🔴"
    action_ar = "شراء" if action == "BUY" else "بيع"
    direction = "⬆️" if action == "BUY" else "⬇️"

    if action == "BUY":
        sl = round(price - STOP_LOSS, 2)
        tp = round(price + TAKE_PROFIT, 2)
    else:
        sl = round(price + STOP_LOSS, 2)
        tp = round(price - TAKE_PROFIT, 2)

    now = datetime.now().strftime("%Y-%m-%d %H:%M")

    return (
        f"🚨 <b>اشارة جديدة!</b>\n\n"
        f"{emoji} <b>اشارة {action_ar} {SYMBOL_NAME}</b> {direction}\n"
        f"━━━━━━━━━━━━━━━━━━━━━\n"
        f"⏰ {now}\n"
        f"💪 القوة: {data['strength']}\n\n"
        f"💰 سعر الدخول: <b>${price:,.2f}</b>\n"
        f"🛑 وقف الخسارة: ${sl:,.2f}\n"
        f"🎯 جني الارباح: ${tp:,.2f}\n"
        f"📏 حجم العقد: {LOT_SIZE}\n\n"
        f"📈 RSI: {data['rsi']}\n"
        f"📊 SMA({SMA_FAST}): ${data['sma_fast']:,.2f}\n"
        f"📊 SMA({SMA_SLOW}): ${data['sma_slow']:,.2f}\n"
        f"📈 اعلى (24س): ${data['high_24h']:,.2f}\n"
        f"📉 ادنى (24س): ${data['low_24h']:,.2f}\n\n"
        f"💡 السبب: {data['reason']}\n"
        f"━━━━━━━━━━━━━━━━━━━━━\n"
        f"🤖 GoldScalper Alpha | 😈 MADE BY ALPHA"
    )


def format_summary(data):
    price = data["price"]
    rsi = data["rsi"]
    change_emoji = "🟢" if data["sma_fast"] > data["sma_slow"] else "🔴"
    trend = "صاعد 📈" if data["sma_fast"] > data["sma_slow"] else "نازل 📉"
    rsi_status = "تشبع شرائي ⚠️" if rsi > 70 else "تشبع بيعي ⚠️" if rsi < 30 else "طبيعي ✅"
    now = datetime.now().strftime("%Y-%m-%d %H:%M")

    return (
        f"📊 <b>ملخص سوق الذهب {SYMBOL_NAME}</b>\n"
        f"━━━━━━━━━━━━━━━━━━━━━\n"
        f"⏰ {now}\n\n"
        f"{change_emoji} السعر: <b>${price:,.2f}</b>\n"
        f"📈 اعلى (24س): ${data['high_24h']:,.2f}\n"
        f"📉 ادنى (24س): ${data['low_24h']:,.2f}\n\n"
        f"📊 RSI({RSI_PERIOD}): {rsi} — {rsi_status}\n"
        f"📊 SMA({SMA_FAST}): ${data['sma_fast']:,.2f}\n"
        f"📊 SMA({SMA_SLOW}): ${data['sma_slow']:,.2f}\n"
        f"📊 الترند: {trend}\n"
        f"━━━━━━━━━━━━━━━━━━━━━\n"
        f"🤖 GoldScalper Alpha"
    )


# ============================================================
# Main
# ============================================================
def main():
    print("🤖 GoldScalper Alpha — Signal Check")
    print("=" * 40)

    mode = sys.argv[1] if len(sys.argv) > 1 else "check"

    data = analyze()
    if data is None:
        print("❌ ما قدرت اجلب بيانات الذهب")
        send_telegram("❌ ما قدرت اجلب بيانات الذهب — السوق مقفل او مشكلة بالبيانات\n🤖 GoldScalper Alpha")
        return

    print(f"💰 السعر: ${data['price']:,.2f}")
    print(f"📊 RSI: {data['rsi']}")
    print(f"📊 الاشارة: {data['action']}")

    if mode == "summary":
        msg = format_summary(data)
        send_telegram(msg)
        print("✅ ملخص السوق ارسل!")
        return

    auto_trade = os.environ.get("METAAPI_TOKEN", "") != ""

    if data["action"] in ("BUY", "SELL"):
        last = load_last_signal()
        if last == data["action"]:
            print(f"⏸️ نفس الاشارة السابقة ({data['action']}) — ما نكرر")
            return

        if auto_trade:
            result = execute_trade(data["action"], data["price"])
            if result and not result.get("skip"):
                action_ar = "شراء" if data["action"] == "BUY" else "بيع"
                if result.get("error"):
                    trade_status = f"\n\n❌ <b>فشل التنفيذ:</b> {result['error'][:100]}"
                else:
                    trade_status = f"\n\n✅ <b>تم التنفيذ التلقائي!</b> صفقة {action_ar} مفتوحة على حسابك"
                msg = format_signal(data) + trade_status
            elif result and result.get("skip"):
                print(f"⏸️ صفقة مفتوحة بالفعل")
                return
            else:
                msg = format_signal(data) + "\n\n⚠️ ما قدر ينفذ — شيك الحساب"
        else:
            msg = format_signal(data)

        if send_telegram(msg):
            save_last_signal(data["action"])
            print(f"🚀 اشارة {data['action']} ارسلت!")
    else:
        save_last_signal("")
        now = datetime.now()
        if now.minute < 5:
            if auto_trade:
                acct = get_account_info()
                if acct:
                    balance = acct.get("balance", 0)
                    equity = acct.get("equity", 0)
                    profit = acct.get("profit", 0)
                    profit_emoji = "🟢" if profit >= 0 else "🔴"
                    acct_line = (
                        f"\n\n💼 <b>حسابك:</b>\n"
                        f"💰 الرصيد: ${balance:,.2f}\n"
                        f"📊 الملكية: ${equity:,.2f}\n"
                        f"{profit_emoji} الربح: ${profit:,.2f}"
                    )
                else:
                    acct_line = ""
                msg = format_summary(data) + acct_line
            else:
                msg = format_summary(data)
            send_telegram(msg)
            print("📊 ملخص كل ساعة ارسل!")
        else:
            print("⏸️ لا اشارة حاليا — السوق هادي")


if __name__ == "__main__":
    main()
