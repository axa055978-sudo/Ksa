"""
Trading Bot Engine
المحرك الرئيسي — يراقب الاسهم، يحلل، يشتري ويبيع
"""

import time
import logging
from datetime import datetime, timedelta

import alpaca_trade_api as tradeapi
import numpy as np

from config import (
    ALPACA_API_KEY, ALPACA_SECRET_KEY, ALPACA_BASE_URL,
    WATCHLIST, RSI_PERIOD, RSI_OVERSOLD, RSI_OVERBOUGHT,
    SMA_FAST, SMA_SLOW, MAX_POSITION_SIZE, STOP_LOSS_PCT,
    TAKE_PROFIT_PCT, MAX_OPEN_POSITIONS, MIN_CASH_RESERVE,
    CHECK_INTERVAL_SEC, BARSET_TIMEFRAME, LOOKBACK_BARS, LOG_FILE
)
from strategy import analyze, Signal

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler(LOG_FILE, encoding="utf-8"),
        logging.StreamHandler()
    ]
)
log = logging.getLogger("TradingBot")


class TradingBot:
    def __init__(self):
        self.api = tradeapi.REST(
            ALPACA_API_KEY, ALPACA_SECRET_KEY,
            base_url=ALPACA_BASE_URL, api_version="v2"
        )
        self.positions_entry = {}  # symbol -> entry price

    # ==========================================================
    # Account Info — معلومات الحساب
    # ==========================================================
    def get_account_info(self) -> dict:
        account = self.api.get_account()
        return {
            "equity": float(account.equity),
            "cash": float(account.cash),
            "buying_power": float(account.buying_power),
            "portfolio_value": float(account.portfolio_value),
            "pnl_today": float(account.equity) - float(account.last_equity),
        }

    # ==========================================================
    # Open Positions — الصفقات المفتوحة
    # ==========================================================
    def get_open_positions(self) -> dict:
        positions = self.api.list_positions()
        result = {}
        for p in positions:
            result[p.symbol] = {
                "qty": int(p.qty),
                "entry_price": float(p.avg_entry_price),
                "current_price": float(p.current_price),
                "pnl": float(p.unrealized_pl),
                "pnl_pct": float(p.unrealized_plpc),
            }
            self.positions_entry[p.symbol] = float(p.avg_entry_price)
        return result

    # ==========================================================
    # Market Status — هل السوق مفتوح؟
    # ==========================================================
    def is_market_open(self) -> bool:
        clock = self.api.get_clock()
        return clock.is_open

    def time_to_open(self) -> str:
        clock = self.api.get_clock()
        if clock.is_open:
            return "السوق مفتوح الحين"
        delta = clock.next_open - clock.timestamp
        hours, remainder = divmod(int(delta.total_seconds()), 3600)
        minutes = remainder // 60
        return f"السوق يفتح بعد {hours} ساعة و {minutes} دقيقة"

    # ==========================================================
    # Get Price Data — جلب بيانات الاسعار
    # ==========================================================
    def get_bars(self, symbol: str) -> np.ndarray:
        end = datetime.now()
        start = end - timedelta(days=LOOKBACK_BARS * 2)
        bars = self.api.get_bars(
            symbol,
            BARSET_TIMEFRAME,
            start=start.strftime("%Y-%m-%d"),
            end=end.strftime("%Y-%m-%d"),
            limit=LOOKBACK_BARS
        )
        closes = np.array([bar.c for bar in bars])
        return closes

    # ==========================================================
    # Execute Buy — تنفيذ شراء
    # ==========================================================
    def execute_buy(self, signal: Signal):
        account = self.get_account_info()
        positions = self.get_open_positions()

        if len(positions) >= MAX_OPEN_POSITIONS:
            log.info(f"⏸️ {signal.symbol}: عدد الصفقات وصل الحد ({MAX_OPEN_POSITIONS})")
            return

        cash_reserve = account["equity"] * MIN_CASH_RESERVE
        available = account["cash"] - cash_reserve
        if available <= 0:
            log.info(f"⏸️ {signal.symbol}: كاش غير كافي")
            return

        if signal.symbol in positions:
            log.info(f"⏸️ {signal.symbol}: عندنا صفقة مفتوحة اصلا")
            return

        position_value = account["equity"] * MAX_POSITION_SIZE * signal.strength
        position_value = min(position_value, available)
        qty = int(position_value / signal.price)

        if qty <= 0:
            log.info(f"⏸️ {signal.symbol}: الكمية صفر — المبلغ صغير")
            return

        try:
            self.api.submit_order(
                symbol=signal.symbol,
                qty=qty,
                side="buy",
                type="market",
                time_in_force="day"
            )
            self.positions_entry[signal.symbol] = signal.price
            log.info(
                f"🟢 شراء {signal.symbol}: {qty} سهم @ ${signal.price:.2f} "
                f"| السبب: {signal.reason}"
            )
        except Exception as e:
            log.error(f"❌ خطأ بالشراء {signal.symbol}: {e}")

    # ==========================================================
    # Execute Sell — تنفيذ بيع
    # ==========================================================
    def execute_sell(self, signal: Signal):
        positions = self.get_open_positions()
        if signal.symbol not in positions:
            return

        pos = positions[signal.symbol]
        try:
            self.api.submit_order(
                symbol=signal.symbol,
                qty=pos["qty"],
                side="sell",
                type="market",
                time_in_force="day"
            )
            pnl = pos["pnl"]
            log.info(
                f"🔴 بيع {signal.symbol}: {pos['qty']} سهم @ ${signal.price:.2f} "
                f"| الربح: ${pnl:.2f} ({pos['pnl_pct']*100:.1f}%) "
                f"| السبب: {signal.reason}"
            )
        except Exception as e:
            log.error(f"❌ خطأ بالبيع {signal.symbol}: {e}")

    # ==========================================================
    # Check Stop Loss / Take Profit — فحص وقف الخسارة وجني الارباح
    # ==========================================================
    def check_risk_management(self):
        positions = self.get_open_positions()
        for symbol, pos in positions.items():
            pnl_pct = pos["pnl_pct"]

            if pnl_pct <= -STOP_LOSS_PCT:
                log.warning(
                    f"🛑 STOP LOSS {symbol}: خسارة {pnl_pct*100:.1f}% "
                    f"تجاوزت الحد ({STOP_LOSS_PCT*100:.0f}%)"
                )
                try:
                    self.api.submit_order(
                        symbol=symbol, qty=pos["qty"],
                        side="sell", type="market", time_in_force="day"
                    )
                    log.info(f"🛑 تم بيع {symbol} — وقف خسارة")
                except Exception as e:
                    log.error(f"❌ خطأ بوقف الخسارة {symbol}: {e}")

            elif pnl_pct >= TAKE_PROFIT_PCT:
                log.info(
                    f"💰 TAKE PROFIT {symbol}: ربح {pnl_pct*100:.1f}% "
                    f"وصل الهدف ({TAKE_PROFIT_PCT*100:.0f}%)"
                )
                try:
                    self.api.submit_order(
                        symbol=symbol, qty=pos["qty"],
                        side="sell", type="market", time_in_force="day"
                    )
                    log.info(f"💰 تم بيع {symbol} — جني ارباح")
                except Exception as e:
                    log.error(f"❌ خطأ بجني الارباح {symbol}: {e}")

    # ==========================================================
    # Main Analysis Loop — دورة التحليل الرئيسية
    # ==========================================================
    def scan_and_trade(self):
        log.info("=" * 60)
        log.info("🔍 بدأ فحص الاسهم...")

        account = self.get_account_info()
        log.info(
            f"💼 المحفظة: ${account['equity']:,.2f} | "
            f"كاش: ${account['cash']:,.2f} | "
            f"ربح اليوم: ${account['pnl_today']:+,.2f}"
        )

        self.check_risk_management()

        for symbol in WATCHLIST:
            try:
                closes = self.get_bars(symbol)
                if len(closes) == 0:
                    continue

                signal = analyze(
                    symbol, closes,
                    rsi_period=RSI_PERIOD,
                    rsi_oversold=RSI_OVERSOLD,
                    rsi_overbought=RSI_OVERBOUGHT,
                    sma_fast_period=SMA_FAST,
                    sma_slow_period=SMA_SLOW
                )

                if signal.action == "BUY":
                    log.info(
                        f"📊 {symbol}: {signal.action} (قوة: {signal.strength:.0%}) "
                        f"— {signal.reason}"
                    )
                    self.execute_buy(signal)

                elif signal.action == "SELL":
                    log.info(
                        f"📊 {symbol}: {signal.action} (قوة: {signal.strength:.0%}) "
                        f"— {signal.reason}"
                    )
                    self.execute_sell(signal)

            except Exception as e:
                log.error(f"❌ خطأ بتحليل {symbol}: {e}")

        positions = self.get_open_positions()
        if positions:
            log.info(f"📌 صفقات مفتوحة: {len(positions)}")
            for sym, pos in positions.items():
                log.info(
                    f"   {sym}: {pos['qty']} سهم | "
                    f"دخول: ${pos['entry_price']:.2f} | "
                    f"حالي: ${pos['current_price']:.2f} | "
                    f"PnL: ${pos['pnl']:+.2f} ({pos['pnl_pct']*100:+.1f}%)"
                )

    # ==========================================================
    # Run — تشغيل البوت
    # ==========================================================
    def run(self):
        log.info("🚀 البوت شغال — Alpaca Paper Trading")
        log.info(f"📋 الاسهم: {', '.join(WATCHLIST)}")
        log.info(f"⚙️ RSI({RSI_PERIOD}): شراء<{RSI_OVERSOLD} | بيع>{RSI_OVERBOUGHT}")
        log.info(f"⚙️ SMA: سريع={SMA_FAST} | بطيء={SMA_SLOW}")
        log.info(f"⚙️ وقف خسارة: {STOP_LOSS_PCT*100:.0f}% | جني ارباح: {TAKE_PROFIT_PCT*100:.0f}%")
        log.info(f"⚙️ اقصى صفقات: {MAX_OPEN_POSITIONS} | حجم الصفقة: {MAX_POSITION_SIZE*100:.0f}%")

        while True:
            try:
                if self.is_market_open():
                    self.scan_and_trade()
                else:
                    log.info(f"💤 {self.time_to_open()}")

                log.info(f"⏳ الفحص القادم بعد {CHECK_INTERVAL_SEC} ثانية...")
                time.sleep(CHECK_INTERVAL_SEC)

            except KeyboardInterrupt:
                log.info("⛔ البوت توقف — شكرا twin!")
                break
            except Exception as e:
                log.error(f"❌ خطأ عام: {e}")
                time.sleep(CHECK_INTERVAL_SEC)
