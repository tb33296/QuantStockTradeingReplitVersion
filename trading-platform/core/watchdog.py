"""
Fail-safe Watchdog Engine.
Monitors heartbeat, memory, connectivity, and enforces forced square-off.
Runs in a background thread independently of the strategy engine.
"""

import threading
import time
from typing import Callable, Optional

import psutil

from config.config import (
    HEARTBEAT_TIMEOUT_SECONDS,
    MEMORY_WARNING_THRESHOLD_MB,
    MEMORY_CRITICAL_THRESHOLD_MB,
    CPU_WARNING_THRESHOLD_PCT,
    HEALTH_CHECK_INTERVAL_SECONDS,
    FORCE_EXIT_TIME,
)
from utils.helpers import get_memory_mb, get_cpu_pct, now_ist
from utils.logger import get_logger
from database import db_manager

logger = get_logger("watchdog")


class Watchdog:
    """
    Background thread that independently:
    - monitors memory and CPU
    - checks for forced square-off time
    - triggers reconnect callbacks on stale feed
    - updates system_health table
    """

    def __init__(self) -> None:
        self._thread: Optional[threading.Thread] = None
        self._running = False
        self._stop_event = threading.Event()

        self._last_tick_time: float = 0.0
        self._reconnect_count: int = 0
        self._api_failures: int = 0
        self._ws_latency_ms: float = 0.0

        self._force_exit_callback: Optional[Callable] = None
        self._reconnect_callback: Optional[Callable] = None
        self._memory_alert_callback: Optional[Callable] = None

    def set_force_exit_callback(self, cb: Callable) -> None:
        self._force_exit_callback = cb

    def set_reconnect_callback(self, cb: Callable) -> None:
        self._reconnect_callback = cb

    def set_memory_alert_callback(self, cb: Callable) -> None:
        self._memory_alert_callback = cb

    def update_tick_time(self, ts: float) -> None:
        self._last_tick_time = ts

    def update_ws_stats(self, reconnect_count: int, latency_ms: float) -> None:
        self._reconnect_count = reconnect_count
        self._ws_latency_ms = latency_ms

    def increment_api_failures(self) -> None:
        self._api_failures += 1

    def start(self) -> None:
        self._running = True
        self._stop_event.clear()
        self._thread = threading.Thread(
            target=self._loop, name="watchdog_thread", daemon=True
        )
        self._thread.start()
        logger.info("Watchdog started.")

    def stop(self) -> None:
        self._running = False
        self._stop_event.set()
        logger.info("Watchdog stopped.")

    def _loop(self) -> None:
        force_exit_triggered = False
        while self._running and not self._stop_event.is_set():
            try:
                self._check_memory()
                self._check_heartbeat()
                self._update_health_db()

                if not force_exit_triggered:
                    force_exit_triggered = self._check_force_exit()

            except Exception as exc:
                logger.error("Watchdog loop error: %s", exc)

            self._stop_event.wait(timeout=HEALTH_CHECK_INTERVAL_SECONDS)

    def _check_memory(self) -> None:
        mem_mb = get_memory_mb()
        if mem_mb >= MEMORY_CRITICAL_THRESHOLD_MB:
            logger.error("CRITICAL: Memory usage %.1f MB exceeds critical threshold!", mem_mb)
            if self._memory_alert_callback:
                self._memory_alert_callback("critical", mem_mb)
        elif mem_mb >= MEMORY_WARNING_THRESHOLD_MB:
            logger.warning("Memory usage %.1f MB exceeds warning threshold.", mem_mb)
            if self._memory_alert_callback:
                self._memory_alert_callback("warning", mem_mb)

    def _check_heartbeat(self) -> None:
        if self._last_tick_time == 0:
            return
        elapsed = time.time() - self._last_tick_time
        if elapsed > HEARTBEAT_TIMEOUT_SECONDS:
            logger.warning(
                "Feed heartbeat timeout: no tick for %.1fs. Triggering reconnect.",
                elapsed,
            )
            if self._reconnect_callback:
                try:
                    self._reconnect_callback()
                except Exception as exc:
                    logger.error("Reconnect callback error: %s", exc)

    def _check_force_exit(self) -> bool:
        current_time = now_ist().time()
        if current_time >= FORCE_EXIT_TIME:
            logger.warning("FORCE EXIT TIME REACHED. Triggering forced square-off.")
            if self._force_exit_callback:
                try:
                    self._force_exit_callback()
                except Exception as exc:
                    logger.error("Force exit callback error: %s", exc)
            return True
        return False

    def _update_health_db(self) -> None:
        mem_mb = get_memory_mb()
        cpu_pct = get_cpu_pct()
        ws_status = "connected" if self._last_tick_time > 0 and (
            time.time() - self._last_tick_time < HEARTBEAT_TIMEOUT_SECONDS
        ) else "disconnected"

        try:
            db_manager.execute(
                """
                INSERT OR REPLACE INTO system_health
                (id, ws_status, ws_latency_ms, reconnect_count, api_failures,
                 memory_mb, cpu_pct, updated_at)
                VALUES (1, ?, ?, ?, ?, ?, ?, datetime('now','localtime'))
                """,
                (ws_status, self._ws_latency_ms, self._reconnect_count,
                 self._api_failures, mem_mb, cpu_pct),
            )
        except Exception as exc:
            logger.error("Health DB update error: %s", exc)
