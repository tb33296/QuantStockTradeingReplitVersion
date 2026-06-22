"""
Utility helpers used across the platform.
"""

import gc
import os
import time
from datetime import datetime, date
from typing import Optional

import psutil
import pytz

from config.config import TIMEZONE


def now_ist() -> datetime:
    """Return current datetime in IST."""
    tz = pytz.timezone(TIMEZONE)
    return datetime.now(tz)


def today_ist() -> date:
    """Return today's date in IST."""
    return now_ist().date()


def ist_time_str() -> str:
    """Return current IST time as HH:MM:SS string."""
    return now_ist().strftime("%H:%M:%S")


def ist_datetime_str() -> str:
    """Return current IST datetime as ISO string."""
    return now_ist().strftime("%Y-%m-%d %H:%M:%S")


def parse_ist(dt_str: str) -> Optional[datetime]:
    """Parse a datetime string and localize to IST."""
    tz = pytz.timezone(TIMEZONE)
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%d-%b-%Y %H:%M:%S"):
        try:
            dt = datetime.strptime(dt_str, fmt)
            return tz.localize(dt)
        except ValueError:
            continue
    return None


def get_memory_mb() -> float:
    """Return current process RSS memory in MB."""
    proc = psutil.Process(os.getpid())
    return proc.memory_info().rss / (1024 * 1024)


def get_cpu_pct() -> float:
    """Return current process CPU usage percentage."""
    proc = psutil.Process(os.getpid())
    return proc.cpu_percent(interval=0.1)


def run_gc() -> None:
    """Explicitly invoke garbage collection."""
    gc.collect()


def round2(value: float) -> float:
    """Round to 2 decimal places."""
    return round(value, 2)


def round4(value: float) -> float:
    """Round to 4 decimal places."""
    return round(value, 4)


def pct_change(old: float, new: float) -> float:
    """Return percentage change from old to new."""
    if old == 0:
        return 0.0
    return round2((new - old) / old * 100)


def clamp(value: float, min_val: float, max_val: float) -> float:
    """Clamp value between min and max."""
    return max(min_val, min(max_val, value))


def safe_divide(numerator: float, denominator: float, default: float = 0.0) -> float:
    """Divide with zero-division protection."""
    if denominator == 0:
        return default
    return numerator / denominator


def trade_id(symbol: str) -> str:
    """Generate a unique trade identifier."""
    ts = int(time.time() * 1000)
    return f"{symbol}_{ts}"


def format_inr(amount: float) -> str:
    """Format number as Indian rupee string."""
    return f"Rs.{amount:,.2f}"


_EQUITY_SUFFIXES = ("-EQ", "-BE", "-BL", "-N", "-A", "-B")


def normalize_symbol(symbol: str) -> str:
    """
    Strip NSE equity series suffixes from a trading symbol.

    Angel One WebSocket ticks arrive with series suffixes such as
    '-EQ' (normal equity), '-BE' (trade-for-trade), '-BL' (block deal).
    Internally the platform stores symbols without these suffixes so that
    token-map lookups, indicator state, and position tracking all share
    the same key.

    Examples:
        'RELIANCE-EQ' -> 'RELIANCE'
        'SBIN-EQ'     -> 'SBIN'
        'BAJAJ-AUTO'  -> 'BAJAJ-AUTO'   (hyphen that is part of name, not suffix)
    """
    for suffix in _EQUITY_SUFFIXES:
        if symbol.endswith(suffix):
            return symbol[: -len(suffix)]
    return symbol
