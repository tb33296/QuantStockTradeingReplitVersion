"""
Risk Management Engine.
Enforces daily drawdown, per-trade risk, position limits, cooldowns, and adaptive sizing.
"""

import time
from datetime import datetime
from typing import Optional

from config.config import (
    CAPITAL,
    MAX_DAILY_DRAWDOWN_PCT,
    PER_TRADE_RISK_PCT,
    MAX_CONCURRENT_POSITIONS,
    LOSS_COOLDOWN_SECONDS,
    CONSECUTIVE_LOSS_LIMIT,
    ATR_STOP_MULTIPLIER,
    ATR_TARGET_MULTIPLIER,
    MIN_SPREAD_PCT,
    MAX_SPREAD_PCT,
    MIN_RVOL_THRESHOLD,
    TIME_RISK_REDUCTION_START,
    TIME_RISK_REDUCTION_FACTOR,
)
from utils.logger import get_logger
from utils.helpers import round2, safe_divide

logger = get_logger("risk_engine")


class RiskEngine:
    """Controls all risk parameters for the trading session."""

    def __init__(self) -> None:
        self._daily_realized_pnl: float = 0.0
        self._open_positions_count: int = 0
        self._consecutive_losses: int = 0
        self._cooldown_until: float = 0.0
        self._trading_halted: bool = False
        self._api_failures: int = 0

    def reset_day(self) -> None:
        self._daily_realized_pnl = 0.0
        self._open_positions_count = 0
        self._consecutive_losses = 0
        self._cooldown_until = 0.0
        self._trading_halted = False
        self._api_failures = 0
        logger.info("Risk engine reset for new trading day.")

    def record_trade_result(self, net_pnl: float) -> None:
        """Record a closed trade result and apply cooldown if needed."""
        self._daily_realized_pnl += net_pnl
        if net_pnl < 0:
            self._consecutive_losses += 1
            if self._consecutive_losses >= CONSECUTIVE_LOSS_LIMIT:
                self._cooldown_until = time.time() + LOSS_COOLDOWN_SECONDS
                logger.warning(
                    "Cooldown activated after %d consecutive losses. Duration: %ds.",
                    self._consecutive_losses, LOSS_COOLDOWN_SECONDS,
                )
        else:
            self._consecutive_losses = 0

        max_loss = CAPITAL * MAX_DAILY_DRAWDOWN_PCT / 100
        if self._daily_realized_pnl <= -max_loss:
            self._trading_halted = True
            logger.warning(
                "TRADING HALTED: Daily drawdown limit reached. PnL: %.2f | Limit: %.2f",
                self._daily_realized_pnl, -max_loss,
            )

    def open_position(self) -> None:
        self._open_positions_count += 1

    def close_position(self) -> None:
        self._open_positions_count = max(0, self._open_positions_count - 1)

    def can_trade(self, market_clock=None) -> bool:
        """Return True if new trades may be entered."""
        if self._trading_halted:
            return False
        if time.time() < self._cooldown_until:
            return False
        if self._open_positions_count >= MAX_CONCURRENT_POSITIONS:
            return False
        if market_clock and not market_clock.is_entry_allowed():
            return False
        return True

    def compute_quantity(
        self,
        entry_price: float,
        stop_loss: float,
        regime_factor: float = 1.0,
        market_clock=None,
    ) -> int:
        """Compute trade size based on per-trade risk and adaptive sizing."""
        risk_per_share = abs(entry_price - stop_loss)
        if risk_per_share <= 0:
            return 0

        risk_amount = CAPITAL * PER_TRADE_RISK_PCT / 100 * regime_factor

        if market_clock and market_clock.current_time() >= TIME_RISK_REDUCTION_START:
            risk_amount *= TIME_RISK_REDUCTION_FACTOR

        qty = int(risk_amount / risk_per_share)
        return max(1, qty)

    def compute_stop_and_target(
        self, direction: str, entry: float, atr: float
    ) -> tuple:
        """Compute stop loss and target from ATR multiples."""
        stop_dist = atr * ATR_STOP_MULTIPLIER
        tgt_dist = atr * ATR_TARGET_MULTIPLIER
        if direction == "BUY":
            stop = round2(entry - stop_dist)
            target = round2(entry + tgt_dist)
        else:
            stop = round2(entry + stop_dist)
            target = round2(entry - tgt_dist)
        return stop, target

    def is_spread_acceptable(self, bid: float, ask: float, price: float) -> bool:
        """Check if bid-ask spread is within configured limits."""
        if price <= 0:
            return False
        spread_pct = safe_divide(ask - bid, price) * 100
        return MIN_SPREAD_PCT <= spread_pct <= MAX_SPREAD_PCT

    def daily_drawdown_pct(self) -> float:
        max_loss = CAPITAL * MAX_DAILY_DRAWDOWN_PCT / 100
        return round2(safe_divide(self._daily_realized_pnl, max_loss) * 100)

    @property
    def is_halted(self) -> bool:
        return self._trading_halted

    @property
    def is_in_cooldown(self) -> bool:
        return time.time() < self._cooldown_until

    @property
    def cooldown_remaining(self) -> float:
        return max(0.0, self._cooldown_until - time.time())

    @property
    def daily_pnl(self) -> float:
        return round2(self._daily_realized_pnl)

    @property
    def open_count(self) -> int:
        return self._open_positions_count

    @property
    def consecutive_losses(self) -> int:
        return self._consecutive_losses
