"""
Tick processor and candle builder.
Normalizes raw WebSocket ticks and aggregates them into 1-min and 5-min candles.
Does NOT store raw ticks. Only persists completed candles.
"""

from collections import defaultdict, deque
from datetime import datetime, timezone
from typing import Callable, Dict, List, Optional, Tuple

import pytz

from config.config import (
    TIMEZONE,
    CANDLE_TIMEFRAMES,
    MAX_CANDLE_HISTORY_1MIN,
    MAX_CANDLE_HISTORY_5MIN,
)
from database import db_manager
from utils.logger import get_logger
from utils.helpers import ist_datetime_str

logger = get_logger("tick_processor")

_HISTORY_LIMITS = {
    1: MAX_CANDLE_HISTORY_1MIN,
    5: MAX_CANDLE_HISTORY_5MIN,
}


class Candle:
    """Represents a single OHLCV candle."""

    __slots__ = ("symbol", "timeframe", "open", "high", "low", "close", "volume", "timestamp", "closed")

    def __init__(self, symbol: str, timeframe: int, price: float, volume: int, timestamp: datetime) -> None:
        self.symbol = symbol
        self.timeframe = timeframe
        self.open = price
        self.high = price
        self.low = price
        self.close = price
        self.volume = volume
        self.timestamp = timestamp
        self.closed = False

    def update(self, price: float, volume: int) -> None:
        self.high = max(self.high, price)
        self.low = min(self.low, price)
        self.close = price
        self.volume += volume

    def to_tuple(self) -> Tuple:
        return (
            self.symbol,
            self.timeframe,
            self.open,
            self.high,
            self.low,
            self.close,
            self.volume,
            self.timestamp.strftime("%Y-%m-%d %H:%M:%S"),
        )


class TickProcessor:
    """
    Receives raw ticks, builds candles for each timeframe,
    and maintains fixed-size in-memory candle histories.
    """

    def __init__(self) -> None:
        self._tz = pytz.timezone(TIMEZONE)
        self._active_candles: Dict[str, Dict[int, Optional[Candle]]] = defaultdict(
            lambda: {tf: None for tf in CANDLE_TIMEFRAMES}
        )
        self._candle_histories: Dict[str, Dict[int, deque]] = defaultdict(
            lambda: {tf: deque(maxlen=_HISTORY_LIMITS.get(tf, 100)) for tf in CANDLE_TIMEFRAMES}
        )
        self._candle_callbacks: List[Callable] = []

    def register_candle_callback(self, callback: Callable) -> None:
        """Called when a candle closes. callback(candle: Candle)."""
        self._candle_callbacks.append(callback)

    def process_tick(self, raw_tick: dict) -> None:
        """Normalize and route a raw WebSocket tick."""
        try:
            symbol = raw_tick.get("trading_symbol") or raw_tick.get("symbol", "")
            ltp = float(raw_tick.get("last_traded_price", 0)) / 100.0
            volume = int(raw_tick.get("volume_trade_for_the_day", 0))
            ts_epoch = raw_tick.get("exchange_timestamp", 0)

            if not symbol or ltp <= 0:
                return

            if ts_epoch:
                ts = datetime.fromtimestamp(ts_epoch / 1000, tz=timezone.utc).astimezone(self._tz)
            else:
                ts = datetime.now(self._tz)

            for tf in CANDLE_TIMEFRAMES:
                self._update_candle(symbol, tf, ltp, volume, ts)

        except Exception as exc:
            logger.error("Tick processing error: %s | tick: %s", exc, raw_tick)

    def _candle_slot(self, ts: datetime, timeframe: int) -> datetime:
        """Return the candle slot start for a given timestamp and timeframe."""
        minute_floor = (ts.minute // timeframe) * timeframe
        return ts.replace(minute=minute_floor, second=0, microsecond=0)

    def _update_candle(self, symbol: str, tf: int, price: float, volume: int, ts: datetime) -> None:
        slot = self._candle_slot(ts, tf)
        active = self._active_candles[symbol][tf]

        if active is None:
            self._active_candles[symbol][tf] = Candle(symbol, tf, price, volume, slot)
            return

        if active.timestamp == slot:
            active.update(price, volume)
        else:
            active.closed = True
            self._on_candle_closed(active)
            self._active_candles[symbol][tf] = Candle(symbol, tf, price, volume, slot)

    def _on_candle_closed(self, candle: Candle) -> None:
        """Persist candle and notify callbacks."""
        self._candle_histories[candle.symbol][candle.timeframe].append(candle)
        self._persist_candle(candle)
        for cb in self._candle_callbacks:
            try:
                cb(candle)
            except Exception as exc:
                logger.error("Candle callback error: %s", exc)

    def _persist_candle(self, candle: Candle) -> None:
        try:
            db_manager.execute(
                """
                INSERT OR IGNORE INTO candles
                (symbol, timeframe, open, high, low, close, volume, timestamp)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                candle.to_tuple(),
            )
        except Exception as exc:
            logger.error("Candle persist error: %s", exc)

    def get_candles(self, symbol: str, timeframe: int) -> List[Candle]:
        """Return the in-memory candle history for a symbol/timeframe."""
        return list(self._candle_histories[symbol][timeframe])

    def get_latest_candle(self, symbol: str, timeframe: int) -> Optional[Candle]:
        hist = self._candle_histories[symbol][timeframe]
        return hist[-1] if hist else None

    def get_active_candle(self, symbol: str, timeframe: int) -> Optional[Candle]:
        return self._active_candles[symbol][timeframe]

    def watched_symbols(self) -> List[str]:
        return list(self._active_candles.keys())
