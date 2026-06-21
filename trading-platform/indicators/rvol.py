"""
Relative Volume (RVOL) indicator.
Compares current period volume to historical average for the same time window.
"""

from collections import deque
from typing import Deque, Dict, List, Optional

from config.config import RVOL_LOOKBACK_DAYS, RVOL_PERIOD_MINUTES
from utils.logger import get_logger

logger = get_logger("rvol")


class RelativeVolume:
    """
    Tracks intraday volume and computes RVOL vs historical baseline.
    Historical baselines are pre-loaded or accumulated over trading days.
    """

    def __init__(self) -> None:
        self._current_volume: int = 0
        self._historical_baselines: Deque[int] = deque(maxlen=RVOL_LOOKBACK_DAYS)
        self._rvol: float = 1.0
        self._period_start_volume: int = 0

    def set_historical_baseline(self, volumes: List[int]) -> None:
        """Load historical same-period volumes (most recent last)."""
        self._historical_baselines.clear()
        for v in volumes[-RVOL_LOOKBACK_DAYS:]:
            self._historical_baselines.append(v)

    def update_volume(self, volume: int) -> None:
        """Update cumulative volume for the current period."""
        self._current_volume = volume
        self._compute()

    def _compute(self) -> None:
        if not self._historical_baselines:
            self._rvol = 1.0
            return
        avg = sum(self._historical_baselines) / len(self._historical_baselines)
        if avg > 0:
            self._rvol = self._current_volume / avg
        else:
            self._rvol = 1.0

    def reset_day(self) -> None:
        if self._current_volume > 0:
            self._historical_baselines.append(self._current_volume)
        self._current_volume = 0
        self._rvol = 1.0

    @property
    def value(self) -> float:
        return round(self._rvol, 2)

    @property
    def is_high(self) -> bool:
        from config.config import MIN_RVOL_THRESHOLD
        return self._rvol >= MIN_RVOL_THRESHOLD

    @property
    def is_valid(self) -> bool:
        return len(self._historical_baselines) > 0
