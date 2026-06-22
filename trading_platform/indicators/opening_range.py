"""
Opening Range indicator.
Tracks the high and low formed in the first N minutes of the session.
"""

from datetime import time
from typing import Optional

from config.config import OPENING_RANGE_PERIOD_MINUTES, MARKET_OPEN_TIME
from utils.logger import get_logger

logger = get_logger("opening_range")


class OpeningRange:
    """
    Captures the high and low during the opening range period.
    Signals breakout when price moves outside the range after it closes.
    """

    def __init__(self) -> None:
        self._high: Optional[float] = None
        self._low: Optional[float] = None
        self._locked: bool = False

    def reset(self) -> None:
        self._high = None
        self._low = None
        self._locked = False

    def update(self, high: float, low: float, candle_time: time) -> None:
        """Feed each 1-min candle during the opening range period."""
        if self._locked:
            return

        cutoff_minute = MARKET_OPEN_TIME.minute + OPENING_RANGE_PERIOD_MINUTES
        cutoff_hour = MARKET_OPEN_TIME.hour + cutoff_minute // 60
        cutoff_minute = cutoff_minute % 60
        cutoff = time(cutoff_hour, cutoff_minute)

        if candle_time >= cutoff:
            self._locked = True
            logger.info(
                "Opening range locked: high=%.2f low=%.2f",
                self._high or 0,
                self._low or 0,
            )
            return

        if self._high is None or high > self._high:
            self._high = high
        if self._low is None or low < self._low:
            self._low = low

    def is_bullish_breakout(self, price: float) -> bool:
        if not self.is_valid or not self._locked:
            return False
        return price > self._high

    def is_bearish_breakout(self, price: float) -> bool:
        if not self.is_valid or not self._locked:
            return False
        return price < self._low

    @property
    def high(self) -> Optional[float]:
        return self._high

    @property
    def low(self) -> Optional[float]:
        return self._low

    @property
    def is_locked(self) -> bool:
        return self._locked

    @property
    def is_valid(self) -> bool:
        return self._high is not None and self._low is not None

    @property
    def range_size(self) -> float:
        if not self.is_valid:
            return 0.0
        return round(self._high - self._low, 2)
