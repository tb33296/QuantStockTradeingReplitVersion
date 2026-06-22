"""
Platform Engine (Orchestrator).
Wires together all subsystems and drives the main trading loop.
"""

import time
from typing import Dict, Optional
import threading

from apscheduler.schedulers.background import BackgroundScheduler

import loginInfo
from config.config import (
    REPORT_GENERATION_TIME,
    MARKET_OPEN_TIME,
    SIGNAL_START_TIME,
    SECTOR_INDEX_TOKENS,
)
from utils.helpers import normalize_symbol
from core.auth_manager import AuthManager
from core.websocket_manager import WebSocketManager
from core.tick_processor import TickProcessor, Candle
from core.indicator_engine import IndicatorEngine
from core.market_clock import MarketClock
from core.market_regime import MarketRegimeEngine
from core.sector_engine import SectorStrengthEngine
from core.stock_selector import StockSelector
from core.risk_engine import RiskEngine
from core.watchdog import Watchdog
from strategies.signal_engine import SignalEngine
from execution.paper_engine import PaperExecutionEngine
from analytics.analytics_engine import AnalyticsEngine
from analytics.report_engine import ReportEngine
from database import db_manager
from utils.logger import get_logger
from utils.helpers import run_gc

logger = get_logger("platform_engine")


class PlatformEngine:
    """
    Central orchestrator. Initializes all subsystems, manages the market day,
    and handles graceful startup/shutdown.
    """

    def __init__(self) -> None:
        self._clock = MarketClock()
        self._auth = AuthManager()
        self._ws: Optional[WebSocketManager] = None
        self._tick_processor = TickProcessor()
        self._indicator_engine = IndicatorEngine()
        self._regime_engine = MarketRegimeEngine()
        self._sector_engine = SectorStrengthEngine()
        self._stock_selector = StockSelector()
        self._risk_engine = RiskEngine()
        self._signal_engine = SignalEngine(self._indicator_engine)
        self._paper_engine = PaperExecutionEngine(self._risk_engine)
        self._analytics = AnalyticsEngine()
        self._report_engine = ReportEngine()
        self._watchdog = Watchdog()
        self._scheduler = BackgroundScheduler(timezone="Asia/Kolkata")

        self._running = False
        self._current_prices: Dict[str, float] = {}
        self._ws_status: str = "disconnected"
        # Reverse map: token -> sector name, built at market open from SECTOR_INDEX_TOKENS.
        self._sector_token_map: Dict[str, str] = {
            token: sector for sector, token in SECTOR_INDEX_TOKENS.items()
        }

    def start(self) -> None:
        """Initialize all subsystems and start the platform."""
        logger.info("Platform starting...")
        db_manager.init_schema()

        if not self._auth.login():
            logger.error("Authentication failed. Platform cannot start.")
            return

        self._setup_watchdog()
        self._setup_scheduler()
        self._register_tick_processor_callbacks()

        self._ws = WebSocketManager(
            auth_token=self._auth.auth_token,
            feed_token=self._auth.feed_token,
            client_id=loginInfo.CLIENT_ID,
            api_key=loginInfo.API_KEY,
        )
        self._ws.register_tick_callback(self._on_tick)
        self._ws.register_status_callback(self._on_ws_status)

        if self._clock.is_market_open():
            self._on_market_open()
        else:
            logger.info("Market not currently open. Scheduler will trigger at 09:15 IST.")

        self._watchdog.start()
        self._ws.start()
        self._scheduler.start()
        self._running = True
        logger.info("Platform running.")

    def stop(self) -> None:
        """Graceful shutdown."""
        logger.info("Platform shutting down...")
        self._running = False
        self._watchdog.stop()
        if self._ws:
            self._ws.stop()
        self._scheduler.shutdown(wait=False)
        self._auth.logout()
        logger.info("Platform stopped.")

    def _on_market_open(self) -> None:
        logger.info("Market open. Setting up watchlist and indicators.")
        self._risk_engine.reset_day()
        self._indicator_engine.reset_day()
        watchlist = self._stock_selector.build_watchlist(self._sector_engine)

        for sym in watchlist:
            self._indicator_engine.register(sym)

        if self._ws:
            token_map = self._stock_selector.get_all_tokens()

            # Add sector index tokens so their ticks are delivered via the same
            # WebSocket stream.  They are routed to sector_engine in _on_tick.
            for sector, token in SECTOR_INDEX_TOKENS.items():
                token_map[token] = "1"
                logger.info("Subscribing sector index %s (token=%s).", sector, token)

            self._ws.subscribe(token_map)

        logger.info("Watchlist active: %s", watchlist)

    def _on_tick(self, raw_tick: dict) -> None:
        self._watchdog.update_tick_time(time.time())
        if self._ws:
            self._watchdog.update_ws_stats(
                self._ws.reconnect_count, self._ws.latency_ms
            )

        # Normalize the trading symbol (strip -EQ and other equity series
        # suffixes) before any downstream code sees it.  Mutating the dict
        # in-place means tick_processor, indicator_engine, and everything else
        # all operate on the same clean key.
        raw_sym = raw_tick.get("trading_symbol", "")
        if raw_sym:
            raw_tick["trading_symbol"] = normalize_symbol(raw_sym)

        token = str(raw_tick.get("token", ""))
        ltp = float(raw_tick.get("last_traded_price", 0)) / 100.0

        # Sector index ticks: route to sector_engine and skip candle/indicator
        # processing (indices have no tradeable equity candles).
        if token in self._sector_token_map:
            if ltp > 0:
                sector = self._sector_token_map[token]
                self._sector_engine.update(sector, ltp)
            return

        self._tick_processor.process_tick(raw_tick)

        symbol = raw_tick.get("trading_symbol", "")
        volume = int(raw_tick.get("volume_trade_for_the_day", 0))

        if symbol and ltp > 0:
            self._current_prices[symbol] = ltp
            self._indicator_engine.on_tick(symbol, ltp, volume)
            self._check_position_exits(symbol, ltp)

    def _on_candle_closed(self, candle: Candle) -> None:
        """Called by tick processor when a candle closes."""
        self._indicator_engine.on_candle(candle)

        if candle.timeframe != 5:
            return

        if not self._clock.is_signal_active():
            return

        sector = self._stock_selector.get_sector(candle.symbol)
        signal = self._signal_engine.evaluate(
            candle,
            sector=sector,
            regime=self._regime_engine.regime,
            sector_engine=self._sector_engine,
        )

        if signal:
            self._paper_engine.execute_signal(signal, self._clock)

    def _check_position_exits(self, symbol: str, price: float) -> None:
        exit_reason = self._paper_engine.update_position(symbol, price)
        if exit_reason:
            self._paper_engine.close_position(symbol, price, exit_reason)

    def _force_exit_all(self) -> None:
        logger.warning("Force exiting all positions.")
        self._paper_engine.force_exit_all(self._current_prices)
        run_gc()

    def _generate_daily_report(self) -> None:
        logger.info("Generating daily report...")
        try:
            path = self._report_engine.generate()
            logger.info("Report saved to %s", path)
        except Exception as exc:
            logger.error("Report generation error: %s", exc)

    def _on_ws_status(self, status: str) -> None:
        self._ws_status = status
        logger.info("WebSocket status: %s", status)
        if status == "failed":
            logger.warning("WebSocket permanently failed — refreshing auth and restarting feed.")
            threading.Thread(
                target=self._reconnect_ws, name="ws_recovery", daemon=True
            ).start()

    def _setup_watchdog(self) -> None:
        self._watchdog.set_force_exit_callback(self._force_exit_all)
        self._watchdog.set_reconnect_callback(self._reconnect_ws)
        self._watchdog.set_memory_alert_callback(
            lambda level, mb: run_gc()
        )

    def _reconnect_ws(self) -> None:
        logger.warning("Reconnect triggered by watchdog.")
        if self._auth.refresh_session():
            if self._ws:
                self._ws.stop()
                self._ws = WebSocketManager(
                    auth_token=self._auth.auth_token,
                    feed_token=self._auth.feed_token,
                    client_id=loginInfo.CLIENT_ID,
                    api_key=loginInfo.API_KEY,
                    
                )
                self._ws.register_tick_callback(self._on_tick)
                self._ws.register_status_callback(self._on_ws_status)
                token_map = self._stock_selector.get_all_tokens()
                self._ws.subscribe(token_map)
                self._ws.start()

    def _register_tick_processor_callbacks(self) -> None:
        self._tick_processor.register_candle_callback(self._on_candle_closed)

    def _setup_scheduler(self) -> None:
        self._scheduler.add_job(
            self._on_market_open,
            "cron",
            hour=MARKET_OPEN_TIME.hour,
            minute=MARKET_OPEN_TIME.minute,
            id="market_open",
        )
        self._scheduler.add_job(
            self._generate_daily_report,
            "cron",
            hour=REPORT_GENERATION_TIME.hour,
            minute=REPORT_GENERATION_TIME.minute,
            id="daily_report",
        )
        self._scheduler.add_job(
            run_gc,
            "interval",
            minutes=30,
            id="gc_cleanup",
        )

    def get_status(self) -> dict:
        """Return current platform state for the dashboard."""
        positions = self._paper_engine.open_positions
        return {
            "ws_status": self._ws_status,
            "regime": self._regime_engine.regime,
            "watchlist_size": len(self._stock_selector.watchlist),
            "open_positions": len(positions),
            "realized_pnl": self._risk_engine.daily_pnl,
            "unrealized_pnl": self._paper_engine.total_unrealized_pnl(),
            "trading_halted": self._risk_engine.is_halted,
            "in_cooldown": self._risk_engine.is_in_cooldown,
            "consecutive_losses": self._risk_engine.consecutive_losses,
            "is_entry_allowed": self._clock.is_entry_allowed(),
        }
