# 🤖 GoldScalper Pro — EA Setup Guide

## الخطوة 1: تحميل MetaTrader 5
1. روح موقع البروكر (Exness, XM, او اي بروكر يدعم MT5)
2. سجل حساب **Demo** اول (تجربة بفلوس وهمية)
3. حمل MT5 وسجل دخول

## الخطوة 2: تثبيت البوت
1. افتح MT5
2. روح: `File` → `Open Data Folder`
3. ادخل مجلد `MQL5` → `Experts`
4. انسخ ملف `GoldScalper_Pro.mq5` هنا
5. ارجع MT5، اضغط `Compile` في MetaEditor
6. او اضغط `Ctrl+F5` بعد فتح الملف في MetaEditor

## الخطوة 3: تشغيل البوت
1. افتح شارت **XAUUSD** (Gold)
2. اختر فريم **M15** (15 دقيقة)
3. من Navigator، اسحب `GoldScalper_Pro` على الشارت
4. فعل `Allow Algo Trading` ✅
5. اضغط OK

## الخطوة 4: الاعدادات المقترحة (مثل HamadProfit)
| الاعداد | القيمة |
|---|---|
| LotSize | 0.02 |
| StopLoss | 300 نقطة |
| TakeProfit | 600 نقطة |
| RSI Period | 14 |
| MaxOpenTrades | 3 |
| MaxDailyLoss | 3% |

## ⚠️ مهم
- **ابدأ بحساب Demo اول!**
- جرب اسبوع على الاقل قبل الحقيقي
- لا تخاطر بأكثر من 2% من حسابك بكل صفقة
