"""
Sector Strength Engine.
Tracks performance of major sector indices and filters trades by sector alignment.
"""

from collections import defaultdict, deque
from typing import Dict, List, Optional

from config.config import TRACKED_SECTORS, SECTOR_SYMBOLS, SECTOR_STRENGTH_LOOKBACK_MINUTES
from utils.logger import get_logger

logger = get_logger("sector_engine")


class SectorStrengthEngine:
    """
    Computes sector strength as percentage change from the day's open.
    Only trades aligned with strong or neutral sectors are allowed.
    """

    def __init__(self) -> None:
        self._open_prices: Dict[str, float] = {}
        self._current_prices: Dict[str, float] = {}
        self._strength: Dict[str, float] = {}
        self._price_history: Dict[str, deque] = defaultdict(
            lambda: deque(maxlen=SECTOR_STRENGTH_LOOKBACK_MINUTES)
        )

    def set_open_price(self, sector: str, price: float) -> None:
        self._open_prices[sector] = price
        self._current_prices[sector] = price
        self._strength[sector] = 0.0

    def update(self, sector: str, price: float) -> None:
        """Update sector price and recompute strength."""
        self._current_prices[sector] = price
        self._price_history[sector].append(price)
        open_px = self._open_prices.get(sector)
        if open_px and open_px > 0:
            self._strength[sector] = round((price - open_px) / open_px * 100, 3)

    def get_strength(self, sector: str) -> float:
        return self._strength.get(sector, 0.0)

    def is_sector_bullish(self, sector: str, threshold: float = 0.1) -> bool:
        return self.get_strength(sector) > threshold

    def is_sector_bearish(self, sector: str, threshold: float = -0.1) -> bool:
        return self.get_strength(sector) < threshold

    def top_sectors(self, n: int = 3) -> List[str]:
        """Return top N strongest sectors."""
        return sorted(self._strength, key=lambda s: self._strength[s], reverse=True)[:n]

    def weak_sectors(self, n: int = 3) -> List[str]:
        """Return bottom N weakest sectors."""
        return sorted(self._strength, key=lambda s: self._strength[s])[:n]

    def is_trade_aligned(self, symbol_sector: str, direction: str) -> bool:
        """Check if a trade direction aligns with the sector trend."""
        strength = self.get_strength(symbol_sector)
        if direction == "BUY" and strength > 0:
            return True
        if direction == "SELL" and strength < 0:
            return True
        return False

    def all_strengths(self) -> Dict[str, float]:
        return dict(self._strength)
