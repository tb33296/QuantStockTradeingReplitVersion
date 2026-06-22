"""
WebSocket Manager for SmartAPI market data feed.
Handles subscription, reconnection, and heartbeat monitoring.
"""

import asyncio
import json
import threading
import time
from collections import deque
from typing import Callable, Dict, List, Optional, Set

from SmartApi.smartWebSocketV2 import SmartWebSocketV2

from config.config import (
    WEBSOCKET_RETRY_LIMIT,
    WEBSOCKET_RETRY_DELAY_SECONDS,
    HEARTBEAT_TIMEOUT_SECONDS,
    WEBSOCKET_PING_INTERVAL_SECONDS,
)
from utils.logger import get_logger

logger = get_logger("websocket_manager")

CORRELATION_ID = "platform_ws_1"
MODE_LTP = 1
MODE_QUOTE = 2
MODE_SNAP = 3


class WebSocketManager:
    """
    Manages the SmartAPI WebSocket feed with auto-reconnect
    and heartbeat monitoring.
    """

    def __init__(
        self,
        auth_token: Optional[str],
        feed_token: Optional[str],
        client_id: Optional[str],
        api_key: Optional[str],
    ) -> None:
        self._auth_token = auth_token or ""
        self._feed_token = feed_token or ""
        self._client_id = client_id or ""
        self._api_key = api_key or ""

        self._ws: Optional[SmartWebSocketV2] = None
        self._thread: Optional[threading.Thread] = None

        self._subscribed_tokens: Dict[str, str] = {}
        self._tick_callbacks: List[Callable] = []
        self._status_callbacks: List[Callable] = []

        self._connected = False
        self._reconnect_count = 0
        self._last_tick_time: float = 0.0
        self._latency_ms: float = 0.0
        self._running = False
        self._stop_event = threading.Event()
        self._ever_connected = False  # True once on_open fires; used to reset retry counter

        self._tick_queue: deque = deque(maxlen=500)

    def register_tick_callback(self, callback: Callable) -> None:
        """Register a function to be called on each incoming tick."""
        self._tick_callbacks.append(callback)

    def register_status_callback(self, callback: Callable) -> None:
        """Register a function to be called on connection status changes."""
        self._status_callbacks.append(callback)

    def subscribe(self, token_map: Dict[str, str]) -> None:
        """
        Subscribe to tokens.
        token_map: {exchange_type: "NSE", token: "1234", symbol: "RELIANCE"}
        Stored as {token: exchange_type}
        """
        self._subscribed_tokens.update(token_map)
        if self._connected and self._ws:
            self._send_subscription(list(token_map.keys()))

    def unsubscribe(self, tokens: List[str]) -> None:
        """Unsubscribe from given tokens."""
        for t in tokens:
            self._subscribed_tokens.pop(t, None)

    def start(self) -> None:
        """Start the WebSocket in a background thread."""
        self._running = True
        self._stop_event.clear()
        self._thread = threading.Thread(
            target=self._run_loop, name="ws_thread", daemon=True
        )
        self._thread.start()
        logger.info("WebSocket thread started.")

    def stop(self) -> None:
        """Gracefully stop the WebSocket."""
        self._running = False
        self._stop_event.set()
        if self._ws:
            try:
                self._ws.close_connection()
            except Exception:
                pass
        logger.info("WebSocket stopped.")

    def _run_loop(self) -> None:
        """Connection loop with retry logic."""
        attempt = 0
        while self._running and not self._stop_event.is_set():
            if attempt >= WEBSOCKET_RETRY_LIMIT:
                logger.error("WebSocket retry limit reached. Giving up.")
                self._notify_status("failed")
                break
            self._ever_connected = False
            try:
                self._connect()
            except Exception as exc:
                logger.error("WebSocket connection error: %s", exc)
            finally:
                self._connected = False
                self._notify_status("disconnected")

            if self._running and not self._stop_event.is_set():
                # Reset counter if we had a clean session — don't penalise normal disconnects
                if self._ever_connected:
                    attempt = 0
                    logger.info("WebSocket session ended cleanly. Reconnecting...")
                else:
                    attempt += 1
                self._reconnect_count += 1
                logger.info(
                    "WebSocket reconnecting in %ds (attempt %d/%d)...",
                    WEBSOCKET_RETRY_DELAY_SECONDS,
                    attempt,
                    WEBSOCKET_RETRY_LIMIT,
                )
                time.sleep(WEBSOCKET_RETRY_DELAY_SECONDS)

    def _connect(self) -> None:
        """Create and run a SmartWebSocketV2 connection."""
        if not self._subscribed_tokens:
            logger.info("No tokens to subscribe — skipping WebSocket connection.")
            self._running = False
            return

        self._ws = SmartWebSocketV2(
            auth_token=self._auth_token,
            api_key="",
            client_code=self._client_id,
            feed_token=self._feed_token,
            max_retry_attempt=0,  # disable SDK-level retry; our _run_loop handles reconnects
        )

        self._ws.on_open = self._on_open
        self._ws.on_data = self._on_data
        self._ws.on_error = self._on_error  # type: ignore[assignment]
        self._ws.on_close = self._on_close

        self._ws.connect()

    def _on_open(self, wsapp) -> None:
        logger.info("WebSocket connected.")
        self._connected = True
        self._ever_connected = True
        self._notify_status("connected")
        if self._subscribed_tokens:
            self._send_subscription(list(self._subscribed_tokens.keys()))

    def _on_data(self, wsapp, data: dict) -> None:
        recv_time = time.time()
        if self._last_tick_time > 0:
            self._latency_ms = (recv_time - self._last_tick_time) * 1000
        self._last_tick_time = recv_time

        self._tick_queue.append(data)
        for cb in self._tick_callbacks:
            try:
                cb(data)
            except Exception as exc:
                logger.error("Tick callback error: %s", exc)

    def _on_error(self, message: str, detail: str = "") -> None:
        logger.error("WebSocket error: %s %s", message, detail)
        self._connected = False

    def _on_close(self, wsapp) -> None:
        logger.warning("WebSocket connection closed.")
        self._connected = False

    def _send_subscription(self, tokens: List[str]) -> None:
        """Send subscribe request for given token list."""
        if not self._ws or not self._connected:
            return
        token_list = [
            {"exchangeType": self._subscribed_tokens.get(t, "1"), "tokens": [t]}
            for t in tokens
        ]
        try:
            self._ws.subscribe(CORRELATION_ID, MODE_QUOTE, token_list)
            logger.info("Subscribed to %d tokens.", len(tokens))
        except Exception as exc:
            logger.error("Subscription error: %s", exc)

    def _notify_status(self, status: str) -> None:
        for cb in self._status_callbacks:
            try:
                cb(status)
            except Exception as exc:
                logger.error("Status callback error: %s", exc)

    @property
    def is_connected(self) -> bool:
        return self._connected

    @property
    def reconnect_count(self) -> int:
        return self._reconnect_count

    @property
    def latency_ms(self) -> float:
        return self._latency_ms

    @property
    def last_tick_time(self) -> float:
        return self._last_tick_time
