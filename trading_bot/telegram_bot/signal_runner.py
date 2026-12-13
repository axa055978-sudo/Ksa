#!/usr/bin/env python3
"""
🤖 Multi-Asset Signal Runner — سكانر شامل لكل الاسواق
ذهب، فضة، نفط، كريبتو، فوركس، اسهم
😈 MADE BY ALPHA 😈
"""

import os
import sys
import json
import requests
from datetime import datetime
from multi_scanner import scan_all, format_full_report, format_market_summary
from auto_trader import is_configured, execute_trade, get_account_info, INSTRUMENT_MAP

TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "")
STATE_FILE = os.environ.get("GITHUB_WORKSPACE", ".") + "/signal_state.json"


def send_telegram(text):
    token = TELEGRAM_BOT_TOKEN.strip()
    chat_id = TELEGRAM_CHAT_ID.strip()

    if not token or not chat_id:
        print("❌ Token او Chat ID ناقص!")
        return False

    url = f"https://api.telegram.org/bot{token}/sendMessage"

    if len(text) > 4000:
        chunks = [text[i:i+4000] for i in range(0, len(text), 4000)]
        for chunk in chunks:
            data = {"chat_id": chat_id, "text": chunk, "parse_mode": "HTML"}
            try:
                r = requests.post(url, json=data, timeout=15)
                if not r.ok:
                    print(f"❌ فشل الارسال: {r.text[:200]}")
                    return False
            except Exception as e:
                print(f"❌ خطأ: {e}")
                return False
        print("✅ تم ارسال الرسالة!")
        return True

    data = {"chat_id": chat_id, "text": text, "parse_mode": "HTML"}
    try:
        r = requests.post(url, json=data, timeout=15)
        if r.ok:
            print("✅ تم ارسال الرسالة!")
            return True
        print(f"❌ فشل الارسال: {r.text[:200]}")
        return False
    except Exception as e:
        print(f"❌ خطأ: {e}")
        return False


def load_last_signals():
    try:
        if os.path.exists(STATE_FILE):
            with open(STATE_FILE) as f:
                return json.load(f)
    except Exception:
        pass
    return {}


def save_last_signals(state):
    try:
        with open(STATE_FILE, "w") as f:
            json.dump(state, f)
    except Exception:
        pass


def main():
    print("🤖 GoldScalper Pro — Multi-Asset Scanner")
    print("=" * 45)

    mode = sys.argv[1] if len(sys.argv) > 1 else "check"

    print("🔍 جاري فحص جميع الاسواق...")
    results = scan_all()

    buy_count = len(results["BUY"])
    sell_count = len(results["SELL"])
    hold_count = len(results["HOLD"])
    print(f"📊 النتائج: شراء={buy_count} | بيع={sell_count} | هادي={hold_count}")

    if mode == "summary":
        msg = format_market_summary(results)
        send_telegram(msg)
        print("✅ ملخص الاسواق ارسل!")
        return

    state = load_last_signals()
    new_signals = []

    for data in results["BUY"] + results["SELL"]:
        symbol = data["symbol"]
        action = data["action"]
        last = state.get(symbol, "")
        if last != action and data["strength"] >= 2:
            new_signals.append(data)
            state[symbol] = action

    for data in results["HOLD"]:
        state[data["symbol"]] = ""

    auto_trade = is_configured()
    trade_results = []

    if new_signals:
        if auto_trade:
            for d in new_signals:
                symbol = d["symbol"]
                if symbol in INSTRUMENT_MAP:
                    info = d["info"]
                    result = execute_trade(symbol, d["action"], d["price"], info["sl"], info["tp"])
                    if result and result.get("success"):
                        trade_results.append(f"✅ {d['info']['name']}: تم التنفيذ")
                    elif result and result.get("skip"):
                        trade_results.append(f"⏸️ {d['info']['name']}: صفقة مفتوحة")
                    elif result and result.get("error"):
                        trade_results.append(f"❌ {d['info']['name']}: {result['error'][:50]}")

        msg = format_full_report({"BUY": [d for d in new_signals if d["action"] == "BUY"],
                                   "SELL": [d for d in new_signals if d["action"] == "SELL"],
                                   "HOLD": results["HOLD"]})

        if auto_trade and trade_results:
            trade_txt = "\n".join(trade_results)
            msg += f"\n\n💼 <b>التنفيذ التلقائي:</b>\n{trade_txt}"

        if send_telegram(msg):
            save_last_signals(state)
            for d in new_signals:
                print(f"  🚀 {d['action']} {d['info']['name']} (قوة: {d['strength_txt']})")
    else:
        now = datetime.now()
        if now.minute < 5:
            msg = format_market_summary(results)
            if auto_trade:
                acct = get_account_info()
                if acct:
                    balance = float(acct.get("balance", 0))
                    unrealized = float(acct.get("unrealizedPL", 0))
                    pl = float(acct.get("pl", 0))
                    pl_emoji = "🟢" if pl >= 0 else "🔴"
                    msg += (
                        f"\n\n💼 <b>حسابك:</b>\n"
                        f"💰 الرصيد: ${balance:,.2f}\n"
                        f"📊 ارباح مفتوحة: ${unrealized:,.2f}\n"
                        f"{pl_emoji} اجمالي الارباح: ${pl:,.2f}"
                    )
            send_telegram(msg)
            print("📊 ملخص كل ساعة ارسل!")
        else:
            print("⏸️ لا اشارات جديدة")


if __name__ == "__main__":
    main()
