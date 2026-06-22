"""
SmartAPI Authentication Manager.
Handles login, token refresh, and session management.
"""

import time
import pyotp
from typing import Any, Optional

from SmartApi import SmartConnect

import loginInfo
from config.config import SMARTAPI_MAX_RETRIES, SMARTAPI_RETRY_DELAY_SECONDS
from utils.logger import get_logger

logger = get_logger("auth_manager")


class AuthManager:
    """Manages Angel One SmartAPI authentication lifecycle."""

    def __init__(self) -> None:
        self._smart_api: Optional[SmartConnect] = None
        self._auth_token: Optional[str] = None
        self._feed_token: Optional[str] = None
        self._refresh_token: Optional[str] = None
        self._logged_in: bool = False

    def login(self) -> bool:
        """Authenticate with SmartAPI using TOTP. Returns True on success."""
        for attempt in range(1, SMARTAPI_MAX_RETRIES + 1):
            try:
                logger.info("SmartAPI login attempt %d/%d", attempt, SMARTAPI_MAX_RETRIES)

                totp = pyotp.TOTP(loginInfo.TOTP_SECRET or "").now()
                smart = SmartConnect(api_key=loginInfo.API_KEY)

                data: Any = smart.generateSession(
                    clientCode=loginInfo.CLIENT_ID,
                    password=loginInfo.PIN,
                    totp=totp,
                )

                if data and data.get("status"):
                    self._smart_api = smart
                    self._auth_token = data["data"]["jwtToken"]
                    self._feed_token = data["data"]["feedToken"]
                    self._refresh_token = data["data"].get("refreshToken")
                    self._logged_in = True
                    logger.info("SmartAPI login successful for client %s", loginInfo.CLIENT_ID)
                    return True
                else:
                    logger.warning("Login failed on attempt %d: %s", attempt, data)

            except Exception as exc:
                logger.error("Login exception on attempt %d: %s", attempt, exc)

            if attempt < SMARTAPI_MAX_RETRIES:
                time.sleep(SMARTAPI_RETRY_DELAY_SECONDS)

        logger.error("All login attempts exhausted. Authentication failed.")
        return False

    def logout(self) -> None:
        """Terminate the SmartAPI session."""
        if self._smart_api and self._logged_in:
            try:
                self._smart_api.terminateSession(loginInfo.CLIENT_ID)
                logger.info("SmartAPI session terminated.")
            except Exception as exc:
                logger.warning("Logout error: %s", exc)
        self._logged_in = False

    def refresh_session(self) -> bool:
        """Re-authenticate if the session has expired."""
        logger.info("Refreshing SmartAPI session...")
        self._logged_in = False
        return self.login()

    @property
    def smart_api(self) -> Optional[SmartConnect]:
        return self._smart_api

    @property
    def auth_token(self) -> Optional[str]:
        return self._auth_token

    @property
    def feed_token(self) -> Optional[str]:
        return self._feed_token

    @property
    def is_logged_in(self) -> bool:
        return self._logged_in

    def get_ltp(self, exchange: str, symbol: str, token: str) -> Optional[float]:
        """Fetch last traded price for a symbol."""
        if not self._smart_api or not self._logged_in:
            return None
        try:
            resp: Any = self._smart_api.ltpData(exchange, symbol, token)
            if resp and resp.get("status"):
                return float(resp["data"]["ltp"])
        except Exception as exc:
            logger.error("LTP fetch error for %s: %s", symbol, exc)
        return None

    def get_candle_data(
        self,
        exchange: str,
        symbol_token: str,
        interval: str,
        from_date: str,
        to_date: str,
    ) -> Optional[list]:
        """Fetch historical candle data from SmartAPI."""
        if not self._smart_api or not self._logged_in:
            return None
        try:
            params = {
                "exchange": exchange,
                "symboltoken": symbol_token,
                "interval": interval,
                "fromdate": from_date,
                "todate": to_date,
            }
            resp: Any = self._smart_api.getCandleData(params)
            if resp and resp.get("status"):
                return resp["data"]
        except Exception as exc:
            logger.error("Candle fetch error for %s: %s", symbol_token, exc)
        return None
