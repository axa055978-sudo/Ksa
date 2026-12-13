#!/usr/bin/env python3
"""
🤖 Auto Trader — ينفذ صفقات على MT5 عبر MetaApi
😈 MADE BY ALPHA 😈
"""

import os
import time
import requests

METAAPI_TOKEN = os.environ.get("METAAPI_TOKEN", "")
METAAPI_ACCOUNT_ID = os.environ.get("METAAPI_ACCOUNT_ID", "")
METAAPI_BASE = "https://mt-client-api-v1.agiliumtrade.agiliumtrade.ai"

SYMBOL = "XAUUSD"
LOT_SIZE = 0.02
STOP_LOSS = 3.0
TAKE_PROFIT = 6.0


def _headers():
    return {"auth-token": METAAPI_TOKEN, "Content-Type": "application/json"}


def get_account_info():
    url = f"{METAAPI_BASE}/users/current/accounts/{METAAPI_ACCOUNT_ID}/account-information"
    try:
        r = requests.get(url, headers=_headers(), timeout=15)
        if r.ok:
            return r.json()
        print(f"❌ account info failed: {r.status_code} {r.text[:200]}")
    except Exception as e:
        print(f"❌ account info error: {e}")
    return None


def get_positions():
    url = f"{METAAPI_BASE}/users/current/accounts/{METAAPI_ACCOUNT_ID}/positions"
    try:
        r = requests.get(url, headers=_headers(), timeout=15)
        if r.ok:
            return r.json()
        print(f"❌ positions failed: {r.status_code}")
    except Exception as e:
        print(f"❌ positions error: {e}")
    return []


def has_open_position():
    positions = get_positions()
    if not positions:
        return None
    for pos in positions:
        if pos.get("symbol") == SYMBOL:
            return pos
    return None


def execute_trade(action, price):
    if not METAAPI_TOKEN or not METAAPI_ACCOUNT_ID:
        print("❌ MetaApi token او account ID ناقص!")
        return None

    existing = has_open_position()
    if existing:
        existing_type = existing.get("type", "")
        if ("BUY" in existing_type and action == "BUY") or \
           ("SELL" in existing_type and action == "SELL"):
            print(f"⏸️ عندك صفقة {action} مفتوحة — ما نكرر")
            return {"skip": True, "reason": "already_open"}

        print(f"🔄 نقفل الصفقة القديمة ونفتح {action}")
        close_position(existing.get("id"))
        time.sleep(1)

    if action == "BUY":
        order_type = "ORDER_TYPE_BUY"
        sl = round(price - STOP_LOSS, 2)
        tp = round(price + TAKE_PROFIT, 2)
    else:
        order_type = "ORDER_TYPE_SELL"
        sl = round(price + STOP_LOSS, 2)
        tp = round(price - TAKE_PROFIT, 2)

    url = f"{METAAPI_BASE}/users/current/accounts/{METAAPI_ACCOUNT_ID}/trade"
    payload = {
        "actionType": order_type,
        "symbol": SYMBOL,
        "volume": LOT_SIZE,
        "stopLoss": sl,
        "takeProfit": tp,
        "comment": "GoldScalper Alpha"
    }

    try:
        r = requests.post(url, json=payload, headers=_headers(), timeout=15)
        result = r.json()
        if r.ok:
            print(f"✅ صفقة {action} تنفذت! order={result}")
            return result
        print(f"❌ فشل تنفيذ الصفقة: {r.status_code} {r.text[:300]}")
        return {"error": r.text[:300]}
    except Exception as e:
        print(f"❌ خطأ: {e}")
        return {"error": str(e)}


def close_position(position_id):
    url = f"{METAAPI_BASE}/users/current/accounts/{METAAPI_ACCOUNT_ID}/trade"
    payload = {
        "actionType": "POSITION_CLOSE_ID",
        "positionId": position_id,
    }
    try:
        r = requests.post(url, json=payload, headers=_headers(), timeout=15)
        if r.ok:
            print(f"✅ صفقة {position_id} انقفلت")
            return True
        print(f"❌ فشل اقفال الصفقة: {r.text[:200]}")
    except Exception as e:
        print(f"❌ خطأ اقفال: {e}")
    return False


def close_all():
    positions = get_positions()
    closed = 0
    for pos in positions or []:
        if pos.get("symbol") == SYMBOL:
            if close_position(pos.get("id")):
                closed += 1
    return closed
