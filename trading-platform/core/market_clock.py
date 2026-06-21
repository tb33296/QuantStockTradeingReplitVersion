"""
Market clock and trading session manager.
Provides time-based gating for all platform components.
"""

from datetime import datetime, date
from typing import Optional

import pytz

from config.config import (
    TIMEZONE,
    MARKET_OPEN_TIME,
    SIGNAL_START_TIME,
    NEW_ENTRY_CUTOFF_TIME,
    FORCE_EXIT_TIME,
    MARKET_CLOSE_TIME,
)
from utils.logger import get_logger

logger = get_logger("market_clock")


class MarketClock:
    """Provides market session awareness based on IST."""

    def __init__(self) -> None:
        self._tz = pytz.timezone(TIMEZONE)

    def now(self) -> datetime:
        return datetime.now(self._tz)

    def current_time(self):
        return self.now().time().replace(second=0, microsecond=0)

    def is_market_open(self) -> bool:
        """True between 09:15 and 15:30."""
        t = self.now().time()
        return MARKET_OPEN_TIME <= t < MARKET_CLOSE_TIME

    def is_signal_active(self) -> bool:
        """True between 09:20 and 14:45."""
        t = self.now().time()
        return SIGNAL_START_TIME <= t < NEW_ENTRY_CUTOFF_TIME

    def is_entry_allowed(self) -> bool:
        """True between 09:20 and 14:45."""
        return self.is_signal_active()

    def is_force_exit_time(self) -> bool:
        """True at or after 15:25."""
        return self.now().time() >= FORCE_EXIT_TIME

    def is_post_market(self) -> bool:
        """True after 15:30."""
        return self.now().time() >= MARKET_CLOSE_TIME

    def seconds_until(self, target_time) -> float:
        """Return seconds until a specific time today."""
        now = self.now()
        target = now.replace(
            hour=target_time.hour,
            minute=target_time.minute,
            second=0,
            microsecond=0,
        )
        diff = (target - now).total_seconds()
        return max(0.0, diff)

    def today_str(self) -> str:
        return self.now().strftime("%Y-%m-%d")

    def now_str(self) -> str:
        return self.now().strftime("%Y-%m-%d %H:%M:%S")
