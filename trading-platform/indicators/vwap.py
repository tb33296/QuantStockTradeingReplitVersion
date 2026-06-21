"""
Session VWAP and Anchored VWAP indicator.
Resets at market open each session.
"""

from collections import deque
from typing import Dict, Optional

from core.tick_processor import Candle
from utils.logger import get_logger

logger = get_logger("vwap")


class SessionVWAP:
    """
    Standard session VWAP. Accumulates (price * volume) / cumulative_volume
    from market open using 1-minute candles.
    """

    def __init__(self) -> None:
        self._cum_pv: float = 0.0
        self._cum_vol: int = 0
        self._vwap: float = 0.0

    def reset(self) -> None:
        self._cum_pv = 0.0
        self._cum_vol = 0
        self._vwap = 0.0

    def update(self, candle: Candle) -> None:
        typical = (candle.high + candle.low + candle.close) / 3.0
        self._cum_pv += typical * candle.volume
        self._cum_vol += candle.volume
        if self._cum_vol > 0:
            self._vwap = self._cum_pv / self._cum_vol

    @property
    def value(self) -> float:
        return round(self._vwap, 2)

    @property
    def is_valid(self) -> bool:
        return self._cum_vol > 0


class AnchoredVWAP:
    """
    Anchored VWAP from a specific candle (open, breakout, or swing).
    Accumulates from the anchor point onward.
    """

    def __init__(self, anchor_mode: str = "open") -> None:
        self._anchor_mode = anchor_mode
        self._anchored = False
        self._cum_pv: float = 0.0
        self._cum_vol: int = 0
        self._vwap: float = 0.0
        self._anchor_price: Optional[float] = None

    def anchor(self, candle: Candle) -> None:
        """Set the anchor candle and start accumulation from it."""
        self._anchored = True
        self._cum_pv = 0.0
        self._cum_vol = 0
        self._vwap = 0.0
        self._anchor_price = (candle.high + candle.low + candle.close) / 3.0
        self.update(candle)
        logger.debug("AWVAP anchored at price %.2f (mode=%s)", self._anchor_price, self._anchor_mode)

    def update(self, candle: Candle) -> None:
        if not self._anchored:
            return
        typical = (candle.high + candle.low + candle.close) / 3.0
        self._cum_pv += typical * candle.volume
        self._cum_vol += candle.volume
        if self._cum_vol > 0:
            self._vwap = self._cum_pv / self._cum_vol

    def reset(self) -> None:
        self._anchored = False
        self._cum_pv = 0.0
        self._cum_vol = 0
        self._vwap = 0.0
        self._anchor_price = None

    @property
    def value(self) -> float:
        return round(self._vwap, 2)

    @property
    def is_valid(self) -> bool:
        return self._anchored and self._cum_vol > 0

    @property
    def anchor_price(self) -> Optional[float]:
        return self._anchor_price

    @property
    def anchor_mode(self) -> str:
        return self._anchor_mode
