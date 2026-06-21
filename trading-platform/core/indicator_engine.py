"""
Indicator Engine.
Manages per-symbol indicator instances and routes candle updates to them.
"""

from typing import Dict, Optional

from indicators.vwap import SessionVWAP, AnchoredVWAP
from indicators.cvd import SyntheticCVD
from indicators.rvol import RelativeVolume
from indicators.atr import ATR
from indicators.opening_range import OpeningRange
from core.tick_processor import Candle
from utils.logger import get_logger

logger = get_logger("indicator_engine")


class SymbolIndicators:
    """All indicator instances for a single symbol."""

    __slots__ = ("vwap", "awvap_open", "awvap_breakout", "cvd", "rvol", "atr", "opening_range")

    def __init__(self) -> None:
        self.vwap = SessionVWAP()
        self.awvap_open = AnchoredVWAP(anchor_mode="open")
        self.awvap_breakout = AnchoredVWAP(anchor_mode="breakout")
        self.cvd = SyntheticCVD()
        self.rvol = RelativeVolume()
        self.atr = ATR()
        self.opening_range = OpeningRange()

    def reset_day(self) -> None:
        self.vwap.reset()
        self.awvap_open.reset()
        self.awvap_breakout.reset()
        self.cvd.reset()
        self.rvol.reset_day()
        self.atr.reset()
        self.opening_range.reset()


class IndicatorEngine:
    """
    Routes candle updates to per-symbol indicator instances.
    Only 1-min candles feed VWAP/CVD; 5-min candles feed ATR.
    """

    def __init__(self) -> None:
        self._symbols: Dict[str, SymbolIndicators] = {}
        self._first_candle_seen: Dict[str, bool] = {}

    def register(self, symbol: str) -> None:
        if symbol not in self._symbols:
            self._symbols[symbol] = SymbolIndicators()
            self._first_candle_seen[symbol] = False

    def reset_day(self) -> None:
        for ind in self._symbols.values():
            ind.reset_day()
        self._first_candle_seen = {s: False for s in self._symbols}
        logger.info("All indicators reset for new day.")

    def on_candle(self, candle: Candle) -> None:
        """Called by TickProcessor when a candle closes."""
        sym = candle.symbol
        if sym not in self._symbols:
            return

        ind = self._symbols[sym]

        if candle.timeframe == 1:
            ind.vwap.update(candle)

            if not self._first_candle_seen[sym]:
                ind.awvap_open.anchor(candle)
                ind.opening_range.update(candle.high, candle.low, candle.timestamp.time())
                self._first_candle_seen[sym] = True
            else:
                ind.awvap_open.update(candle)
                ind.opening_range.update(candle.high, candle.low, candle.timestamp.time())

            ind.cvd.update(candle.close, candle.volume)

        if candle.timeframe == 5:
            ind.atr.update(candle.high, candle.low, candle.close)

    def on_tick(self, symbol: str, price: float, volume: int) -> None:
        """Feed raw tick data to CVD and RVOL."""
        if symbol not in self._symbols:
            return
        ind = self._symbols[symbol]
        ind.rvol.update_volume(volume)

    def get(self, symbol: str) -> Optional[SymbolIndicators]:
        return self._symbols.get(symbol)

    def anchor_breakout_awvap(self, symbol: str, candle: Candle) -> None:
        """Anchor breakout AWVAP to a specific candle."""
        if symbol in self._symbols:
            self._symbols[symbol].awvap_breakout.anchor(candle)
