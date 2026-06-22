"""
Paper Execution Engine.
Simulates order fills with realistic slippage. Does NOT send real orders.
"""

import random
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional

from config.config import TIMEZONE
from execution.charges import ChargesEngine, ChargeBreakdown
from strategies.signal_engine import Signal
from core.risk_engine import RiskEngine
from database import db_manager
from utils.helpers import round2, trade_id, ist_datetime_str
from utils.logger import get_logger

logger = get_logger("paper_engine")

SLIPPAGE_TICKS = 2
TICK_SIZE = 0.05


@dataclass
class OpenPosition:
    trade_id: str
    symbol: str
    direction: str
    entry_price: float
    quantity: int
    stop_loss: float
    target: float
    trailing_stop: Optional[float]
    entry_time: str
    strategy: str
    score: int
    sector: str
    regime: str
    current_price: float = 0.0
    unrealized_pnl: float = 0.0
    charges: float = 0.0


class PaperExecutionEngine:
    """
    Simulates paper trade fills, slippage, and lifecycle management.
    """

    def __init__(self, risk_engine: RiskEngine) -> None:
        self._risk = risk_engine
        self._charges_engine = ChargesEngine()
        self._positions: dict[str, OpenPosition] = {}

    def execute_signal(self, signal: Signal, market_clock) -> Optional[OpenPosition]:
        """
        Attempt to open a paper position from a signal.
        Returns the position if accepted, None if rejected.
        """
        if not self._risk.can_trade(market_clock):
            logger.debug("Trade rejected for %s: risk engine blocked.", signal.symbol)
            return None

        if signal.symbol in self._positions:
            logger.debug("Trade rejected for %s: position already open.", signal.symbol)
            return None

        filled_price = self._simulate_fill(signal.entry_price, signal.direction)
        stop, target = self._risk.compute_stop_and_target(
            signal.direction, filled_price, signal.atr
        )

        regime_factor = 1.0
        qty = self._risk.compute_quantity(filled_price, stop, regime_factor)
        if qty <= 0:
            return None

        tid = trade_id(signal.symbol)
        entry_time = ist_datetime_str()

        pos = OpenPosition(
            trade_id=tid,
            symbol=signal.symbol,
            direction=signal.direction,
            entry_price=filled_price,
            quantity=qty,
            stop_loss=stop,
            target=target,
            trailing_stop=None,
            entry_time=entry_time,
            strategy=signal.strategy,
            score=signal.score,
            sector=signal.sector,
            regime=signal.regime,
            current_price=filled_price,
        )

        self._positions[signal.symbol] = pos
        self._risk.open_position()
        self._persist_open_position(pos)

        logger.info(
            "PAPER FILL | %s %s qty=%d @ %.2f | SL=%.2f TGT=%.2f | strategy=%s score=%d",
            signal.direction, signal.symbol, qty, filled_price, stop, target, signal.strategy, signal.score,
        )
        return pos

    def update_position(self, symbol: str, current_price: float) -> Optional[str]:
        """
        Update unrealized PnL and check stop/target. Returns exit reason or None.
        """
        pos = self._positions.get(symbol)
        if not pos:
            return None

        pos.current_price = current_price

        if pos.direction == "BUY":
            pos.unrealized_pnl = round2((current_price - pos.entry_price) * pos.quantity)
        else:
            pos.unrealized_pnl = round2((pos.entry_price - current_price) * pos.quantity)

        self._update_trailing_stop(pos, current_price)
        self._update_db_position(pos)

        return self._check_exit_conditions(pos, current_price)

    def force_exit_all(self, current_prices: dict) -> None:
        """Force close all open positions at end of session."""
        symbols = list(self._positions.keys())
        for sym in symbols:
            price = current_prices.get(sym, self._positions[sym].current_price)
            self.close_position(sym, price, "force_exit_eod")

    def close_position(
        self, symbol: str, exit_price: float, reason: str
    ) -> Optional[dict]:
        """Close a position and record the completed trade."""
        pos = self._positions.pop(symbol, None)
        if not pos:
            return None

        filled_exit = self._simulate_fill(exit_price, "SELL" if pos.direction == "BUY" else "BUY")

        if pos.direction == "BUY":
            gross_pnl = round2((filled_exit - pos.entry_price) * pos.quantity)
        else:
            gross_pnl = round2((pos.entry_price - filled_exit) * pos.quantity)

        charges = self._charges_engine.compute(
            pos.entry_price, filled_exit, pos.quantity, pos.direction
        )
        net_pnl = round2(gross_pnl - charges.total)
        exit_time = ist_datetime_str()

        self._risk.close_position()
        self._risk.record_trade_result(net_pnl)
        self._persist_closed_trade(pos, filled_exit, exit_time, gross_pnl, charges.total, net_pnl, reason)
        self._delete_open_position(pos.trade_id)

        logger.info(
            "CLOSED | %s %s qty=%d entry=%.2f exit=%.2f gross=%.2f charges=%.2f net=%.2f reason=%s",
            pos.direction, symbol, pos.quantity, pos.entry_price, filled_exit,
            gross_pnl, charges.total, net_pnl, reason,
        )

        return {
            "trade_id": pos.trade_id,
            "symbol": symbol,
            "direction": pos.direction,
            "gross_pnl": gross_pnl,
            "charges": charges.total,
            "net_pnl": net_pnl,
            "exit_reason": reason,
        }

    def _check_exit_conditions(self, pos: OpenPosition, price: float) -> Optional[str]:
        if pos.direction == "BUY":
            if price <= pos.stop_loss:
                return "stop_loss"
            if price >= pos.target:
                return "target"
            if pos.trailing_stop and price <= pos.trailing_stop:
                return "trailing_stop"
        else:
            if price >= pos.stop_loss:
                return "stop_loss"
            if price <= pos.target:
                return "target"
            if pos.trailing_stop and price >= pos.trailing_stop:
                return "trailing_stop"
        return None

    def _update_trailing_stop(self, pos: OpenPosition, price: float) -> None:
        from config.config import TRAILING_STOP_ACTIVATION_PCT, TRAILING_STOP_DISTANCE_PCT
        activation_move = pos.entry_price * TRAILING_STOP_ACTIVATION_PCT / 100
        trail_dist = price * TRAILING_STOP_DISTANCE_PCT / 100

        if pos.direction == "BUY":
            if price >= pos.entry_price + activation_move:
                new_trail = round2(price - trail_dist)
                if pos.trailing_stop is None or new_trail > pos.trailing_stop:
                    pos.trailing_stop = new_trail
        else:
            if price <= pos.entry_price - activation_move:
                new_trail = round2(price + trail_dist)
                if pos.trailing_stop is None or new_trail < pos.trailing_stop:
                    pos.trailing_stop = new_trail

    def _simulate_fill(self, price: float, direction: str) -> float:
        slippage = SLIPPAGE_TICKS * TICK_SIZE
        noise = random.uniform(0, slippage)
        if direction == "BUY":
            return round2(price + noise)
        else:
            return round2(price - noise)

    def _persist_open_position(self, pos: OpenPosition) -> None:
        try:
            db_manager.execute(
                """
                INSERT OR REPLACE INTO open_positions
                (trade_id, symbol, direction, entry_price, quantity, stop_loss, target,
                 trailing_stop, current_price, unrealized_pnl, entry_time, strategy, score)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    pos.trade_id, pos.symbol, pos.direction, pos.entry_price,
                    pos.quantity, pos.stop_loss, pos.target, pos.trailing_stop,
                    pos.current_price, pos.unrealized_pnl, pos.entry_time,
                    pos.strategy, pos.score,
                ),
            )
        except Exception as exc:
            logger.error("Persist open position error: %s", exc)

    def _update_db_position(self, pos: OpenPosition) -> None:
        try:
            db_manager.execute(
                """
                UPDATE open_positions
                SET current_price=?, unrealized_pnl=?, trailing_stop=?,
                    updated_at=datetime('now','localtime')
                WHERE trade_id=?
                """,
                (pos.current_price, pos.unrealized_pnl, pos.trailing_stop, pos.trade_id),
            )
        except Exception as exc:
            logger.error("Update position error: %s", exc)

    def _delete_open_position(self, tid: str) -> None:
        try:
            db_manager.execute("DELETE FROM open_positions WHERE trade_id=?", (tid,))
        except Exception as exc:
            logger.error("Delete position error: %s", exc)

    def _persist_closed_trade(
        self, pos: OpenPosition, exit_price: float, exit_time: str,
        gross_pnl: float, charges: float, net_pnl: float, reason: str,
    ) -> None:
        try:
            db_manager.execute(
                """
                INSERT INTO trades
                (trade_id, symbol, direction, entry_price, exit_price, quantity,
                 entry_time, exit_time, stop_loss, target, strategy, score, status,
                 gross_pnl, charges, net_pnl, exit_reason, sector, regime)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'closed', ?, ?, ?, ?, ?, ?)
                """,
                (
                    pos.trade_id, pos.symbol, pos.direction, pos.entry_price,
                    exit_price, pos.quantity, pos.entry_time, exit_time,
                    pos.stop_loss, pos.target, pos.strategy, pos.score,
                    gross_pnl, charges, net_pnl, reason, pos.sector, pos.regime,
                ),
            )
        except Exception as exc:
            logger.error("Persist trade error: %s", exc)

    @property
    def open_positions(self) -> dict:
        return dict(self._positions)

    def total_unrealized_pnl(self) -> float:
        return round2(sum(p.unrealized_pnl for p in self._positions.values()))
