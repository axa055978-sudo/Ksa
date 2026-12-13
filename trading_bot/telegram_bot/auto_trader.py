#!/usr/bin/env python3
"""
🤖 Auto Trader — ينفذ صفقات عبر OANDA API (مجاني)
يدعم: ذهب، فضة، نفط، فوركس
😈 MADE BY ALPHA 😈
"""

import os
import requests

OANDA_API_KEY = os.environ.get("OANDA_API_KEY", "")
OANDA_ACCOUNT_ID = os.environ.get("OANDA_ACCOUNT_ID", "")
OANDA_BASE = "https://api-fxpractice.oanda.com"

INSTRUMENT_MAP = {
    "GC=F":     {"oanda": "XAU_USD",  "units_buy": 1,    "units_sell": -1,    "pip": 0.01},
    "SI=F":     {"oanda": "XAG_USD",  "units_buy": 10,   "units_sell": -10,   "pip": 0.001},
    "CL=F":     {"oanda": "WTICO_USD","units_buy": 10,   "units_sell": -10,   "pip": 0.01},
    "EURUSD=X": {"oanda": "EUR_USD",  "units_buy": 1000, "units_sell": -1000, "pip": 0.0001},
    "GBPUSD=X": {"oanda": "GBP_USD",  "units_buy": 1000, "units_sell": -1000, "pip": 0.0001},
}


def _headers():
    return {
        "Authorization": f"Bearer {OANDA_API_KEY}",
        "Content-Type": "application/json",
    }


def is_configured():
    return bool(OANDA_API_KEY and OANDA_ACCOUNT_ID)


def get_account_info():
    if not is_configured():
        return None
    url = f"{OANDA_BASE}/v3/accounts/{OANDA_ACCOUNT_ID}/summary"
    try:
        r = requests.get(url, headers=_headers(), timeout=15)
        if r.ok:
            return r.json().get("account", {})
        print(f"❌ account info: {r.status_code} {r.text[:200]}")
    except Exception as e:
        print(f"❌ account error: {e}")
    return None


def get_open_trades(instrument=None):
    if not is_configured():
        return []
    url = f"{OANDA_BASE}/v3/accounts/{OANDA_ACCOUNT_ID}/openTrades"
    try:
        r = requests.get(url, headers=_headers(), timeout=15)
        if r.ok:
            trades = r.json().get("trades", [])
            if instrument:
                trades = [t for t in trades if t.get("instrument") == instrument]
            return trades
        print(f"❌ trades: {r.status_code}")
    except Exception as e:
        print(f"❌ trades error: {e}")
    return []


def execute_trade(yf_symbol, action, price, sl_distance, tp_distance):
    if not is_configured():
        print("❌ OANDA API key او Account ID ناقص!")
        return None

    mapping = INSTRUMENT_MAP.get(yf_symbol)
    if not mapping:
        print(f"⏸️ {yf_symbol} مو مدعوم للتداول التلقائي")
        return {"skip": True, "reason": "unsupported"}

    instrument = mapping["oanda"]

    existing = get_open_trades(instrument)
    for trade in existing:
        trade_units = float(trade.get("currentUnits", 0))
        if (action == "BUY" and trade_units > 0) or (action == "SELL" and trade_units < 0):
            print(f"⏸️ صفقة {action} مفتوحة بالفعل على {instrument}")
            return {"skip": True, "reason": "already_open"}

    for trade in existing:
        trade_units = float(trade.get("currentUnits", 0))
        if (action == "BUY" and trade_units < 0) or (action == "SELL" and trade_units > 0):
            close_trade(trade["id"])

    units = mapping["units_buy"] if action == "BUY" else mapping["units_sell"]

    if action == "BUY":
        sl_price = round(price - sl_distance, 5)
        tp_price = round(price + tp_distance, 5)
    else:
        sl_price = round(price + sl_distance, 5)
        tp_price = round(price - tp_distance, 5)

    url = f"{OANDA_BASE}/v3/accounts/{OANDA_ACCOUNT_ID}/orders"
    payload = {
        "order": {
            "type": "MARKET",
            "instrument": instrument,
            "units": str(units),
            "stopLossOnFill": {"price": f"{sl_price:.5f}"},
            "takeProfitOnFill": {"price": f"{tp_price:.5f}"},
            "comment": "GoldScalper Pro",
        }
    }

    try:
        r = requests.post(url, json=payload, headers=_headers(), timeout=15)
        result = r.json()
        if r.ok or r.status_code == 201:
            fill = result.get("orderFillTransaction", {})
            print(f"✅ صفقة {action} {instrument} تنفذت! price={fill.get('price')}")
            return {"success": True, "fill": fill}
        print(f"❌ فشل: {r.status_code} {r.text[:300]}")
        return {"error": r.text[:200]}
    except Exception as e:
        print(f"❌ خطأ: {e}")
        return {"error": str(e)}


def close_trade(trade_id):
    url = f"{OANDA_BASE}/v3/accounts/{OANDA_ACCOUNT_ID}/trades/{trade_id}/close"
    try:
        r = requests.put(url, headers=_headers(), timeout=15)
        if r.ok:
            print(f"✅ صفقة {trade_id} انقفلت")
            return True
        print(f"❌ فشل اقفال: {r.text[:200]}")
    except Exception as e:
        print(f"❌ خطأ اقفال: {e}")
    return False


def close_all():
    trades = get_open_trades()
    closed = 0
    for trade in trades:
        if close_trade(trade["id"]):
            closed += 1
    return closed
