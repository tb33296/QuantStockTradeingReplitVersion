"""
Synthetic Cumulative Volume Delta (CVD) using uptick/downtick methodology.
No true orderflow data is used.
"""

from collections import deque
from typing import Optional

from config.config import CVD_BUFFER_SIZE, CVD_UPTICK_WEIGHT, CVD_DOWNTICK_WEIGHT
from utils.logger import get_logger

logger = get_logger("cvd")


class SyntheticCVD:
    """
    Accumulates buying/selling pressure using price direction between ticks.
    Uptick (price > prev) adds volume; downtick subtracts.
    """

    def __init__(self) -> None:
        self._prev_price: Optional[float] = None
        self._cvd: float = 0.0
        self._history: deque = deque(maxlen=CVD_BUFFER_SIZE)

    def reset(self) -> None:
        self._prev_price = None
        self._cvd = 0.0
        self._history.clear()

    def update(self, price: float, volume: int) -> None:
        if self._prev_price is None:
            self._prev_price = price
            return

        if price > self._prev_price:
            self._cvd += volume * CVD_UPTICK_WEIGHT
        elif price < self._prev_price:
            self._cvd -= volume * CVD_DOWNTICK_WEIGHT

        self._prev_price = price
        self._history.append(self._cvd)

    @property
    def value(self) -> float:
        return round(self._cvd, 2)

    @property
    def is_bullish(self) -> bool:
        return self._cvd > 0

    @property
    def is_bearish(self) -> bool:
        return self._cvd < 0

    def slope(self, periods: int = 5) -> float:
        """Return recent CVD slope (positive = accelerating buying)."""
        if len(self._history) < periods:
            return 0.0
        recent = list(self._history)[-periods:]
        return round(recent[-1] - recent[0], 2)

    @property
    def is_valid(self) -> bool:
        return self._prev_price is not None
