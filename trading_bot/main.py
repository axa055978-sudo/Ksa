#!/usr/bin/env python3
"""
🚀 Trading Bot — Mean Reversion + RSI
Alpaca Paper Trading

التشغيل:
    python main.py              # تشغيل البوت
    python main.py --status     # حالة الحساب
    python main.py --scan       # فحص مرة واحدة بدون لووب
    python main.py --positions  # الصفقات المفتوحة
"""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from bot import TradingBot


def print_banner():
    print("""
╔══════════════════════════════════════════════╗
║  🤖 KSA Trading Bot — Paper Trading         ║
║  📊 Strategy: Mean Reversion + RSI           ║
║  🏦 Platform: Alpaca Markets                 ║
║                                              ║
║  😈 MADE BY ALPHA 😈                         ║
╚══════════════════════════════════════════════╝
    """)


def main():
    print_banner()
    bot = TradingBot()

    if len(sys.argv) > 1:
        cmd = sys.argv[1]

        if cmd == "--status":
            info = bot.get_account_info()
            print(f"\n💼 حالة الحساب:")
            print(f"   القيمة الاجمالية: ${info['equity']:,.2f}")
            print(f"   الكاش المتاح:    ${info['cash']:,.2f}")
            print(f"   القوة الشرائية:  ${info['buying_power']:,.2f}")
            print(f"   ربح/خسارة اليوم: ${info['pnl_today']:+,.2f}")
            print(f"\n⏰ {bot.time_to_open()}")

        elif cmd == "--scan":
            print("🔍 فحص مرة واحدة...\n")
            bot.scan_and_trade()
            print("\n✅ تم الفحص!")

        elif cmd == "--positions":
            positions = bot.get_open_positions()
            if not positions:
                print("\n📭 لا يوجد صفقات مفتوحة")
            else:
                print(f"\n📌 الصفقات المفتوحة ({len(positions)}):")
                total_pnl = 0
                for sym, pos in positions.items():
                    total_pnl += pos["pnl"]
                    emoji = "🟢" if pos["pnl"] >= 0 else "🔴"
                    print(
                        f"   {emoji} {sym}: {pos['qty']} سهم | "
                        f"دخول: ${pos['entry_price']:.2f} | "
                        f"حالي: ${pos['current_price']:.2f} | "
                        f"PnL: ${pos['pnl']:+.2f} ({pos['pnl_pct']*100:+.1f}%)"
                    )
                print(f"\n   💰 اجمالي الربح/الخسارة: ${total_pnl:+,.2f}")

        else:
            print(f"❌ امر غير معروف: {cmd}")
            print("الاوامر المتاحة: --status | --scan | --positions")

    else:
        print("🚀 تشغيل البوت في وضع التداول المستمر...")
        print("⛔ اضغط Ctrl+C للايقاف\n")
        bot.run()


if __name__ == "__main__":
    main()
