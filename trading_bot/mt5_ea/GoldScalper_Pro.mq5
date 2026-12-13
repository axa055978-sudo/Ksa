//+------------------------------------------------------------------+
//|                                           GoldScalper_Pro.mq5    |
//|                                          MADE BY ALPHA           |
//|                     Gold XAUUSD Scalping EA — Mean Reversion+RSI |
//+------------------------------------------------------------------+
#property copyright "MADE BY ALPHA"
#property version   "1.00"
#property description "بوت سكالبينج الذهب — استراتيجية RSI + Mean Reversion"
#property description "يشتغل على XAUUSD — MetaTrader 5"

#include <Trade\Trade.mqh>
#include <Trade\PositionInfo.mqh>
#include <Trade\AccountInfo.mqh>

//+------------------------------------------------------------------+
//| اعدادات الاستراتيجية                                              |
//+------------------------------------------------------------------+
input group "=== استراتيجية RSI ==="
input int    RSI_Period       = 14;       // فترة RSI
input double RSI_Oversold     = 30.0;     // مستوى التشبع البيعي (شراء)
input double RSI_Overbought   = 70.0;     // مستوى التشبع الشرائي (بيع)
input ENUM_TIMEFRAMES RSI_TF  = PERIOD_M15; // الفريم الزمني

input group "=== المتوسطات المتحركة ==="
input int    SMA_Fast         = 10;       // المتوسط السريع
input int    SMA_Slow         = 30;       // المتوسط البطيء

input group "=== ادارة المخاطر ==="
input double LotSize          = 0.02;     // حجم العقد (مثل HamadProfit)
input double StopLoss_Points  = 300;      // وقف الخسارة بالنقاط ($3 للذهب)
input double TakeProfit_Points= 600;      // جني الارباح بالنقاط ($6 للذهب)
input double TrailingStop_Pts = 200;      // تريلنق ستوب بالنقاط
input int    MaxOpenTrades    = 3;        // اقصى عدد صفقات مفتوحة
input double MaxDailyLoss_Pct = 3.0;      // اقصى خسارة يومية %
input double MaxRiskPerTrade  = 2.0;      // اقصى مخاطرة لكل صفقة %

input group "=== فلترة الوقت ==="
input int    StartHour        = 8;        // ساعة البداية (سيرفر)
input int    EndHour          = 20;       // ساعة النهاية (سيرفر)
input bool   TradeOnFriday    = false;    // تداول يوم الجمعة؟

input group "=== اعدادات عامة ==="
input int    MagicNumber      = 20250101; // رقم التعريف
input int    Slippage         = 30;       // الانزلاق المسموح
input string BotComment       = "GoldScalper_Alpha"; // تعليق الصفقة

CTrade         trade;
CPositionInfo  posInfo;
CAccountInfo   accInfo;

int handleRSI;
int handleSMA_Fast;
int handleSMA_Slow;
double dailyStartBalance;
datetime lastBarTime;

//+------------------------------------------------------------------+
//| Expert initialization                                             |
//+------------------------------------------------------------------+
int OnInit()
{
   trade.SetExpertMagicNumber(MagicNumber);
   trade.SetDeviationInPoints(Slippage);
   trade.SetTypeFilling(ORDER_FILLING_IOC);

   handleRSI = iRSI(_Symbol, RSI_TF, RSI_Period, PRICE_CLOSE);
   handleSMA_Fast = iMA(_Symbol, RSI_TF, SMA_Fast, 0, MODE_SMA, PRICE_CLOSE);
   handleSMA_Slow = iMA(_Symbol, RSI_TF, SMA_Slow, 0, MODE_SMA, PRICE_CLOSE);

   if(handleRSI == INVALID_HANDLE || handleSMA_Fast == INVALID_HANDLE || handleSMA_Slow == INVALID_HANDLE)
   {
      Print("❌ فشل تحميل المؤشرات");
      return INIT_FAILED;
   }

   dailyStartBalance = accInfo.Balance();
   lastBarTime = 0;

   Print("🚀 GoldScalper Pro شغال — MADE BY ALPHA");
   Print("💰 الرصيد: $", DoubleToString(accInfo.Balance(), 2));
   Print("📊 الاستراتيجية: RSI(", RSI_Period, ") + SMA(", SMA_Fast, "/", SMA_Slow, ")");
   Print("📏 اللوت: ", DoubleToString(LotSize, 2), " | SL: ", StopLoss_Points, " | TP: ", TakeProfit_Points);

   return INIT_SUCCEEDED;
}

//+------------------------------------------------------------------+
//| Expert deinitialization                                           |
//+------------------------------------------------------------------+
void OnDeinit(const int reason)
{
   IndicatorRelease(handleRSI);
   IndicatorRelease(handleSMA_Fast);
   IndicatorRelease(handleSMA_Slow);
   Print("⛔ GoldScalper Pro توقف");
}

//+------------------------------------------------------------------+
//| هل الوقت مناسب للتداول؟                                          |
//+------------------------------------------------------------------+
bool IsTradeTime()
{
   MqlDateTime dt;
   TimeToStruct(TimeCurrent(), dt);

   if(dt.day_of_week == 0) return false;
   if(dt.day_of_week == 5 && !TradeOnFriday) return false;
   if(dt.hour < StartHour || dt.hour >= EndHour) return false;

   return true;
}

//+------------------------------------------------------------------+
//| هل تجاوزنا الخسارة اليومية؟                                      |
//+------------------------------------------------------------------+
bool IsDailyLossExceeded()
{
   MqlDateTime dt;
   TimeToStruct(TimeCurrent(), dt);

   static int lastDay = -1;
   if(dt.day != lastDay)
   {
      dailyStartBalance = accInfo.Balance();
      lastDay = dt.day;
   }

   double currentLoss = dailyStartBalance - accInfo.Balance();
   double maxLoss = dailyStartBalance * MaxDailyLoss_Pct / 100.0;

   if(currentLoss >= maxLoss)
   {
      Print("🛑 تجاوزنا الخسارة اليومية: $", DoubleToString(currentLoss, 2),
            " / $", DoubleToString(maxLoss, 2));
      return true;
   }
   return false;
}

//+------------------------------------------------------------------+
//| عدد الصفقات المفتوحة للبوت                                       |
//+------------------------------------------------------------------+
int CountOpenTrades()
{
   int count = 0;
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      if(posInfo.SelectByIndex(i))
      {
         if(posInfo.Symbol() == _Symbol && posInfo.Magic() == MagicNumber)
            count++;
      }
   }
   return count;
}

//+------------------------------------------------------------------+
//| جلب قيم المؤشرات                                                 |
//+------------------------------------------------------------------+
bool GetIndicatorValues(double &rsi, double &smaFast, double &smaSlow,
                        double &prevSmaFast, double &prevSmaSlow)
{
   double rsiBuffer[1], fastBuffer[2], slowBuffer[2];

   if(CopyBuffer(handleRSI, 0, 0, 1, rsiBuffer) != 1) return false;
   if(CopyBuffer(handleSMA_Fast, 0, 0, 2, fastBuffer) != 2) return false;
   if(CopyBuffer(handleSMA_Slow, 0, 0, 2, slowBuffer) != 2) return false;

   rsi = rsiBuffer[0];
   smaFast = fastBuffer[1];
   smaSlow = slowBuffer[1];
   prevSmaFast = fastBuffer[0];
   prevSmaSlow = slowBuffer[0];

   return true;
}

//+------------------------------------------------------------------+
//| تحديد الاشارة                                                    |
//+------------------------------------------------------------------+
int GetSignal()
{
   double rsi, smaFast, smaSlow, prevFast, prevSlow;

   if(!GetIndicatorValues(rsi, smaFast, smaSlow, prevFast, prevSlow))
      return 0;

   // === اشارة شراء ===
   // RSI تحت 30 (تشبع بيعي) + ترند صاعد
   if(rsi < RSI_Oversold)
   {
      if(smaFast > smaSlow)
      {
         Print("📊 اشارة شراء قوية: RSI=", DoubleToString(rsi, 1),
               " + ترند صاعد (SMA ", DoubleToString(smaFast, 2),
               " > ", DoubleToString(smaSlow, 2), ")");
         return 1;
      }
      // تقاطع ذهبي
      if(prevFast <= prevSlow && smaFast > smaSlow)
      {
         Print("📊 تقاطع ذهبي + RSI منخفض: RSI=", DoubleToString(rsi, 1));
         return 1;
      }
   }

   // === اشارة بيع ===
   // RSI فوق 70 (تشبع شرائي) + ترند نازل
   if(rsi > RSI_Overbought)
   {
      if(smaFast < smaSlow)
      {
         Print("📊 اشارة بيع قوية: RSI=", DoubleToString(rsi, 1),
               " + ترند نازل (SMA ", DoubleToString(smaFast, 2),
               " < ", DoubleToString(smaSlow, 2), ")");
         return -1;
      }
      // تقاطع الموت
      if(prevFast >= prevSlow && smaFast < smaSlow)
      {
         Print("📊 تقاطع الموت + RSI مرتفع: RSI=", DoubleToString(rsi, 1));
         return -1;
      }
   }

   return 0; // لا اشارة
}

//+------------------------------------------------------------------+
//| حساب حجم اللوت بناء على المخاطرة                                 |
//+------------------------------------------------------------------+
double CalculateLot()
{
   double riskAmount = accInfo.Balance() * MaxRiskPerTrade / 100.0;
   double tickValue = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_VALUE);
   double tickSize = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_SIZE);

   if(tickValue <= 0 || tickSize <= 0 || StopLoss_Points <= 0)
      return LotSize;

   double pointValue = tickValue / tickSize * _Point;
   double calculatedLot = riskAmount / (StopLoss_Points * pointValue);

   double minLot = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MIN);
   double maxLot = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MAX);
   double lotStep = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_STEP);

   calculatedLot = MathFloor(calculatedLot / lotStep) * lotStep;
   calculatedLot = MathMax(calculatedLot, minLot);
   calculatedLot = MathMin(calculatedLot, MathMin(maxLot, LotSize));

   return calculatedLot;
}

//+------------------------------------------------------------------+
//| فتح صفقة                                                        |
//+------------------------------------------------------------------+
void OpenTrade(int signal)
{
   double price, sl, tp;
   double lot = CalculateLot();
   double point = SymbolInfoDouble(_Symbol, SYMBOL_POINT);

   if(signal == 1) // شراء
   {
      price = SymbolInfoDouble(_Symbol, SYMBOL_ASK);
      sl = price - StopLoss_Points * point;
      tp = price + TakeProfit_Points * point;

      if(trade.Buy(lot, _Symbol, price, sl, tp, BotComment))
         Print("🟢 شراء XAUUSD: ", DoubleToString(lot, 2), " لوت @ $",
               DoubleToString(price, 2), " | SL: $", DoubleToString(sl, 2),
               " | TP: $", DoubleToString(tp, 2));
      else
         Print("❌ فشل الشراء: ", trade.ResultRetcodeDescription());
   }
   else if(signal == -1) // بيع
   {
      price = SymbolInfoDouble(_Symbol, SYMBOL_BID);
      sl = price + StopLoss_Points * point;
      tp = price - TakeProfit_Points * point;

      if(trade.Sell(lot, _Symbol, price, sl, tp, BotComment))
         Print("🔴 بيع XAUUSD: ", DoubleToString(lot, 2), " لوت @ $",
               DoubleToString(price, 2), " | SL: $", DoubleToString(sl, 2),
               " | TP: $", DoubleToString(tp, 2));
      else
         Print("❌ فشل البيع: ", trade.ResultRetcodeDescription());
   }
}

//+------------------------------------------------------------------+
//| تريلنق ستوب — يحمي الارباح                                      |
//+------------------------------------------------------------------+
void ManageTrailingStop()
{
   if(TrailingStop_Pts <= 0) return;

   double point = SymbolInfoDouble(_Symbol, SYMBOL_POINT);

   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      if(!posInfo.SelectByIndex(i)) continue;
      if(posInfo.Symbol() != _Symbol || posInfo.Magic() != MagicNumber) continue;

      double currentSL = posInfo.StopLoss();
      double openPrice = posInfo.PriceOpen();

      if(posInfo.PositionType() == POSITION_TYPE_BUY)
      {
         double bid = SymbolInfoDouble(_Symbol, SYMBOL_BID);
         double newSL = bid - TrailingStop_Pts * point;

         if(bid > openPrice + TrailingStop_Pts * point)
         {
            if(newSL > currentSL || currentSL == 0)
            {
               trade.PositionModify(posInfo.Ticket(), newSL, posInfo.TakeProfit());
               Print("📈 تريلنق ستوب شراء: SL = $", DoubleToString(newSL, 2));
            }
         }
      }
      else if(posInfo.PositionType() == POSITION_TYPE_SELL)
      {
         double ask = SymbolInfoDouble(_Symbol, SYMBOL_ASK);
         double newSL = ask + TrailingStop_Pts * point;

         if(ask < openPrice - TrailingStop_Pts * point)
         {
            if(newSL < currentSL || currentSL == 0)
            {
               trade.PositionModify(posInfo.Ticket(), newSL, posInfo.TakeProfit());
               Print("📉 تريلنق ستوب بيع: SL = $", DoubleToString(newSL, 2));
            }
         }
      }
   }
}

//+------------------------------------------------------------------+
//| Expert tick function                                              |
//+------------------------------------------------------------------+
void OnTick()
{
   // نشتغل بس على شمعة جديدة
   datetime currentBarTime = iTime(_Symbol, RSI_TF, 0);
   if(currentBarTime == lastBarTime)
   {
      ManageTrailingStop();
      return;
   }
   lastBarTime = currentBarTime;

   // فحص الوقت
   if(!IsTradeTime())
      return;

   // فحص الخسارة اليومية
   if(IsDailyLossExceeded())
      return;

   // فحص عدد الصفقات
   if(CountOpenTrades() >= MaxOpenTrades)
   {
      ManageTrailingStop();
      return;
   }

   // تحليل واشارة
   int signal = GetSignal();
   if(signal != 0)
      OpenTrade(signal);

   ManageTrailingStop();
}

//+------------------------------------------------------------------+
//| عرض معلومات على الشارت                                           |
//+------------------------------------------------------------------+
void OnChartEvent(const int id, const long &lparam,
                  const double &dparam, const string &sparam)
{
   // يمكن اضافة واجهة رسومية هنا لاحقا
}
//+------------------------------------------------------------------+
