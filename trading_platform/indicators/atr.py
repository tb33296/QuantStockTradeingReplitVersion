"""
Average True Range (ATR) indicator using Wilder's smoothing.
"""

from collections import deque
from typing import Optional

from config.config import ATR_PERIOD
from utils.logger import get_logger

logger = get_logger("atr")


class ATR:
    """Wilder's ATR using a fixed-period rolling buffer."""

    def __init__(self, period: int = ATR_PERIOD) -> None:
        self._period = period
        self._prev_close: Optional[float] = None
        self._tr_buffer: deque = deque(maxlen=period)
        self._atr: float = 0.0
        self._initialized: bool = False

    def reset(self) -> None:
        self._prev_close = None
        self._tr_buffer.clear()
        self._atr = 0.0
        self._initialized = False

    def update(self, high: float, low: float, close: float) -> None:
        if self._prev_close is None:
            self._prev_close = close
            return

        true_range = max(
            high - low,
            abs(high - self._prev_close),
            abs(low - self._prev_close),
        )
        self._tr_buffer.append(true_range)
        self._prev_close = close

        if len(self._tr_buffer) == self._period:
            if not self._initialized:
                self._atr = sum(self._tr_buffer) / self._period
                self._initialized = True
            else:
                self._atr = (self._atr * (self._period - 1) + true_range) / self._period

    @property
    def value(self) -> float:
        return round(self._atr, 4)

    @property
    def is_valid(self) -> bool:
        return self._initialized
