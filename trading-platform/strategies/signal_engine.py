"""
Signal Engine.
Runs all trading strategies and returns scored, filtered signals.
"""

from dataclasses import dataclass, field
from typing import List, Optional

from config.config import MIN_TRADE_SCORE, MIN_RVOL_THRESHOLD
from core.indicator_engine import IndicatorEngine, SymbolIndicators
from core.tick_processor import Candle
from utils.logger import get_logger

logger = get_logger("signal_engine")


@dataclass
class Signal:
    symbol: str
    direction: str
    strategy: str
    score: int
    entry_price: float
    atr: float
    sector: str = ""
    regime: str = ""
    notes: List[str] = field(default_factory=list)


class SignalEngine:
    """
    Evaluates all strategies per candle close and emits high-quality signals.
    Strategies: Trend Continuation, Mean Reversion, Opening Range Breakout.
    """

    def __init__(self, indicator_engine: IndicatorEngine) -> None:
        self._ind = indicator_engine

    def evaluate(
        self,
        candle: Candle,
        sector: str = "",
        regime: str = "range",
        sector_engine=None,
    ) -> Optional[Signal]:
        """
        Evaluate the symbol on candle close and return a signal or None.
        Only 5-minute candles trigger full strategy evaluation.
        """
        if candle.timeframe != 5:
            return None

        ind = self._ind.get(candle.symbol)
        if not ind:
            return None

        signals = []

        s = self._trend_continuation(candle, ind, sector, regime, sector_engine)
        if s:
            signals.append(s)

        s = self._opening_range_breakout(candle, ind, sector, regime, sector_engine)
        if s:
            signals.append(s)

        s = self._mean_reversion(candle, ind, sector, regime, sector_engine)
        if s:
            signals.append(s)

        if not signals:
            return None

        best = max(signals, key=lambda x: x.score)
        if best.score >= MIN_TRADE_SCORE:
            logger.info(
                "Signal: %s | %s | score=%d | strategy=%s",
                best.symbol, best.direction, best.score, best.strategy,
            )
            return best
        return None

    def _score_signal(
        self,
        symbol: str,
        direction: str,
        ind: SymbolIndicators,
        price: float,
        sector: str,
        regime: str,
        sector_engine,
        notes: List[str],
    ) -> int:
        score = 0

        if ind.vwap.is_valid:
            if direction == "BUY" and price > ind.vwap.value:
                score += 1
                notes.append("above_vwap")
            elif direction == "SELL" and price < ind.vwap.value:
                score += 1
                notes.append("below_vwap")

        if ind.awvap_open.is_valid:
            if direction == "BUY" and price > ind.awvap_open.value:
                score += 1
                notes.append("above_awvap")
            elif direction == "SELL" and price < ind.awvap_open.value:
                score += 1
                notes.append("below_awvap")

        if ind.cvd.is_valid:
            if direction == "BUY" and ind.cvd.is_bullish:
                score += 1
                notes.append("bullish_cvd")
            elif direction == "SELL" and ind.cvd.is_bearish:
                score += 1
                notes.append("bearish_cvd")

        if ind.rvol.is_valid and ind.rvol.value >= MIN_RVOL_THRESHOLD:
            score += 1
            notes.append(f"rvol_{ind.rvol.value:.1f}x")

        if sector_engine and sector:
            if sector_engine.is_trade_aligned(sector, direction):
                score += 1
                notes.append("sector_aligned")

        if regime == "trend":
            score += 1
            notes.append("trend_regime")

        return score

    def _trend_continuation(
        self,
        candle: Candle,
        ind: SymbolIndicators,
        sector: str,
        regime: str,
        sector_engine,
    ) -> Optional[Signal]:
        if not ind.vwap.is_valid or not ind.atr.is_valid:
            return None

        price = candle.close
        vwap = ind.vwap.value

        if regime not in ("trend", "range"):
            return None

        direction = None
        if price > vwap and candle.close > candle.open:
            direction = "BUY"
        elif price < vwap and candle.close < candle.open:
            direction = "SELL"

        if not direction:
            return None

        notes: List[str] = ["trend_continuation"]
        score = self._score_signal(
            candle.symbol, direction, ind, price, sector, regime, sector_engine, notes
        )

        return Signal(
            symbol=candle.symbol,
            direction=direction,
            strategy="trend_continuation",
            score=score,
            entry_price=price,
            atr=ind.atr.value,
            sector=sector,
            regime=regime,
            notes=notes,
        )

    def _opening_range_breakout(
        self,
        candle: Candle,
        ind: SymbolIndicators,
        sector: str,
        regime: str,
        sector_engine,
    ) -> Optional[Signal]:
        if not ind.opening_range.is_locked or not ind.opening_range.is_valid:
            return None
        if not ind.atr.is_valid:
            return None

        price = candle.close
        direction = None

        if ind.opening_range.is_bullish_breakout(price):
            direction = "BUY"
        elif ind.opening_range.is_bearish_breakout(price):
            direction = "SELL"

        if not direction:
            return None

        notes: List[str] = ["orb"]
        score = self._score_signal(
            candle.symbol, direction, ind, price, sector, regime, sector_engine, notes
        )

        return Signal(
            symbol=candle.symbol,
            direction=direction,
            strategy="opening_range_breakout",
            score=score,
            entry_price=price,
            atr=ind.atr.value,
            sector=sector,
            regime=regime,
            notes=notes,
        )

    def _mean_reversion(
        self,
        candle: Candle,
        ind: SymbolIndicators,
        sector: str,
        regime: str,
        sector_engine,
    ) -> Optional[Signal]:
        if regime not in ("range",):
            return None
        if not ind.vwap.is_valid or not ind.atr.is_valid:
            return None

        price = candle.close
        vwap = ind.vwap.value
        atr = ind.atr.value

        direction = None
        if price < vwap - 1.5 * atr and ind.cvd.slope() > 0:
            direction = "BUY"
        elif price > vwap + 1.5 * atr and ind.cvd.slope() < 0:
            direction = "SELL"

        if not direction:
            return None

        notes: List[str] = ["mean_reversion"]
        score = self._score_signal(
            candle.symbol, direction, ind, price, sector, regime, sector_engine, notes
        )

        return Signal(
            symbol=candle.symbol,
            direction=direction,
            strategy="mean_reversion",
            score=score,
            entry_price=price,
            atr=ind.atr.value,
            sector=sector,
            regime=regime,
            notes=notes,
        )
