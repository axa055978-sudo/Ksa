"""
Mean Reversion + RSI Strategy
السهم اذا نزل وايد (RSI < 30) ونقطع المتوسط = نشتري
السهم اذا طلع وايد (RSI > 70) = نبيع ونجني الارباح
"""

import numpy as np
from dataclasses import dataclass


@dataclass
class Signal:
    symbol: str
    action: str      # "BUY" | "SELL" | "HOLD"
    strength: float   # 0.0 to 1.0
    rsi: float
    sma_fast: float
    sma_slow: float
    price: float
    reason: str


def compute_rsi(closes: np.ndarray, period: int = 14) -> float:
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


def compute_sma(closes: np.ndarray, period: int) -> float:
    if len(closes) < period:
        return closes[-1] if len(closes) > 0 else 0.0
    return np.mean(closes[-period:])


def compute_volatility(closes: np.ndarray, period: int = 20) -> float:
    if len(closes) < period:
        return 0.0
    returns = np.diff(closes[-period:]) / closes[-period - 1:-1]
    return float(np.std(returns))


def analyze(symbol: str, closes: np.ndarray, rsi_period: int = 14,
            rsi_oversold: float = 30, rsi_overbought: float = 70,
            sma_fast_period: int = 10, sma_slow_period: int = 30) -> Signal:
    if len(closes) < max(rsi_period + 1, sma_slow_period):
        return Signal(
            symbol=symbol, action="HOLD", strength=0.0,
            rsi=50.0, sma_fast=0.0, sma_slow=0.0,
            price=float(closes[-1]) if len(closes) > 0 else 0.0,
            reason="بيانات غير كافية"
        )

    price = float(closes[-1])
    rsi = compute_rsi(closes, rsi_period)
    sma_fast = compute_sma(closes, sma_fast_period)
    sma_slow = compute_sma(closes, sma_slow_period)
    volatility = compute_volatility(closes)

    action = "HOLD"
    strength = 0.0
    reason = ""

    # ============================================================
    # BUY Signal — اشارة شراء
    # RSI تحت 30 (السهم oversold) + السعر فوق المتوسط البطيء
    # ============================================================
    if rsi < rsi_oversold:
        strength = (rsi_oversold - rsi) / rsi_oversold
        if sma_fast > sma_slow:
            action = "BUY"
            strength = min(strength * 1.5, 1.0)
            reason = f"RSI={rsi:.1f} (oversold) + trend صاعد"
        elif price > sma_slow:
            action = "BUY"
            strength = min(strength * 1.2, 1.0)
            reason = f"RSI={rsi:.1f} (oversold) + السعر فوق SMA"
        else:
            action = "BUY"
            strength *= 0.7
            reason = f"RSI={rsi:.1f} (oversold) بس الترند نازل — حذر"

    # ============================================================
    # SELL Signal — اشارة بيع
    # RSI فوق 70 (السهم overbought)
    # ============================================================
    elif rsi > rsi_overbought:
        strength = (rsi - rsi_overbought) / (100 - rsi_overbought)
        if sma_fast < sma_slow:
            action = "SELL"
            strength = min(strength * 1.5, 1.0)
            reason = f"RSI={rsi:.1f} (overbought) + trend نازل"
        else:
            action = "SELL"
            strength *= 0.8
            reason = f"RSI={rsi:.1f} (overbought)"

    # ============================================================
    # Trend crossover signals — اشارات التقاطع
    # ============================================================
    elif len(closes) >= sma_slow_period + 1:
        prev_sma_fast = compute_sma(closes[:-1], sma_fast_period)
        prev_sma_slow = compute_sma(closes[:-1], sma_slow_period)

        if prev_sma_fast <= prev_sma_slow and sma_fast > sma_slow:
            action = "BUY"
            strength = 0.5
            reason = "تقاطع ذهبي — SMA السريع قطع البطيء صعودا"

        elif prev_sma_fast >= prev_sma_slow and sma_fast < sma_slow:
            action = "SELL"
            strength = 0.5
            reason = "تقاطع الموت — SMA السريع قطع البطيء نزولا"

    if action == "HOLD":
        reason = f"RSI={rsi:.1f} — لا اشارة واضحة"

    if volatility > 0.04:
        strength *= 0.7
        reason += " (تقلب عالي — حجم اقل)"

    return Signal(
        symbol=symbol, action=action, strength=strength,
        rsi=rsi, sma_fast=sma_fast, sma_slow=sma_slow,
        price=price, reason=reason
    )
