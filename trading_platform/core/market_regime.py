"""
Market Regime Engine.
Classifies the current market day as trend, range, volatile, or weak.
Regime affects position sizing, strategy activation, and aggressiveness.
"""

from collections import deque
from typing import Optional

from config.config import (
    REGIME_TREND_ADX_THRESHOLD,
    REGIME_VOLATILE_RANGE_PCT,
    REGIME_WEAK_BREADTH_THRESHOLD,
    REGIME_LABELS,
)
from utils.logger import get_logger

logger = get_logger("market_regime")


class MarketRegimeEngine:
    """
    Classifies market regime using Nifty 50 intraday price action.
    Updates on each new 5-minute candle.
    """

    def __init__(self) -> None:
        self._regime: str = "range"
        self._nifty_candles: deque = deque(maxlen=20)
        self._day_high: float = 0.0
        self._day_low: float = float("inf")
        self._open_price: float = 0.0
        self._breadth_pct: float = 50.0

    def set_open_price(self, price: float) -> None:
        self._open_price = price
        self._day_high = price
        self._day_low = price

    def update(self, high: float, low: float, close: float) -> None:
        """Update with latest Nifty 5-min candle."""
        self._nifty_candles.append({"high": high, "low": low, "close": close})
        self._day_high = max(self._day_high, high)
        self._day_low = min(self._day_low, low)
        self._classify()

    def set_breadth(self, advancing_pct: float) -> None:
        """Set market breadth (% of stocks advancing)."""
        self._breadth_pct = advancing_pct

    def _classify(self) -> None:
        if len(self._nifty_candles) < 3:
            return

        candles = list(self._nifty_candles)
        closes = [c["close"] for c in candles]
        highs = [c["high"] for c in candles]
        lows = [c["low"] for c in candles]

        day_range_pct = 0.0
        if self._open_price > 0:
            day_range_pct = (self._day_high - self._day_low) / self._open_price * 100

        adx_proxy = self._compute_adx_proxy(highs, lows, closes)

        if self._breadth_pct < REGIME_WEAK_BREADTH_THRESHOLD:
            self._regime = "weak"
        elif day_range_pct > REGIME_VOLATILE_RANGE_PCT and adx_proxy < REGIME_TREND_ADX_THRESHOLD:
            self._regime = "volatile"
        elif adx_proxy >= REGIME_TREND_ADX_THRESHOLD:
            self._regime = "trend"
        else:
            self._regime = "range"

        logger.debug(
            "Regime: %s | ADX proxy: %.1f | Day range: %.2f%% | Breadth: %.1f%%",
            self._regime, adx_proxy, day_range_pct, self._breadth_pct,
        )

    def _compute_adx_proxy(self, highs: list, lows: list, closes: list) -> float:
        """Simplified directional movement proxy."""
        if len(closes) < 5:
            return 0.0
        recent = closes[-5:]
        gains = sum(max(recent[i] - recent[i - 1], 0) for i in range(1, len(recent)))
        losses = sum(max(recent[i - 1] - recent[i], 0) for i in range(1, len(recent)))
        total = gains + losses
        if total == 0:
            return 0.0
        return abs(gains - losses) / total * 100

    @property
    def regime(self) -> str:
        return self._regime

    def sizing_factor(self) -> float:
        """Return position sizing multiplier based on regime."""
        from config.config import (
            ADAPTIVE_SIZING_TREND_FACTOR,
            ADAPTIVE_SIZING_RANGE_FACTOR,
            ADAPTIVE_SIZING_VOLATILE_FACTOR,
            ADAPTIVE_SIZING_WEAK_FACTOR,
        )
        mapping = {
            "trend": ADAPTIVE_SIZING_TREND_FACTOR,
            "range": ADAPTIVE_SIZING_RANGE_FACTOR,
            "volatile": ADAPTIVE_SIZING_VOLATILE_FACTOR,
            "weak": ADAPTIVE_SIZING_WEAK_FACTOR,
        }
        return mapping.get(self._regime, ADAPTIVE_SIZING_RANGE_FACTOR)

    def is_trading_allowed(self) -> bool:
        return self._regime != "weak"
