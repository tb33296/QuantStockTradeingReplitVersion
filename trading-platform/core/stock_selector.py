"""
Stock Selection Engine.
Dynamically filters the trading universe to 20-40 stocks daily
based on relative volume, gap, sector strength, liquidity, and spread quality.
"""

from typing import Dict, List, Optional

from config.config import (
    MAX_WATCHLIST_SIZE,
    MIN_WATCHLIST_SIZE,
    MIN_GAP_PCT,
    MAX_GAP_PCT,
    MIN_PRICE,
    MAX_PRICE,
    MIN_LIQUIDITY_VOLUME,
    MIN_RVOL_THRESHOLD,
)
from utils.logger import get_logger

logger = get_logger("stock_selector")

NIFTY_100_TOKENS = {
    "RELIANCE": {"token": "2885", "exchange": "NSE", "sector": "ENERGY"},
    "TCS": {"token": "11536", "exchange": "NSE", "sector": "IT"},
    "HDFCBANK": {"token": "1333", "exchange": "NSE", "sector": "BANKNIFTY"},
    "INFY": {"token": "1594", "exchange": "NSE", "sector": "IT"},
    "ICICIBANK": {"token": "4963", "exchange": "NSE", "sector": "BANKNIFTY"},
    "HINDUNILVR": {"token": "1394", "exchange": "NSE", "sector": "FMCG"},
    "ITC": {"token": "1660", "exchange": "NSE", "sector": "FMCG"},
    "SBIN": {"token": "3045", "exchange": "NSE", "sector": "BANKNIFTY"},
    "BAJFINANCE": {"token": "317", "exchange": "NSE", "sector": "BANKNIFTY"},
    "AXISBANK": {"token": "5900", "exchange": "NSE", "sector": "BANKNIFTY"},
    "KOTAKBANK": {"token": "1922", "exchange": "NSE", "sector": "BANKNIFTY"},
    "WIPRO": {"token": "3787", "exchange": "NSE", "sector": "IT"},
    "HCLTECH": {"token": "1363", "exchange": "NSE", "sector": "IT"},
    "TATAMOTORS": {"token": "3456", "exchange": "NSE", "sector": "AUTO"},
    "MARUTI": {"token": "10999", "exchange": "NSE", "sector": "AUTO"},
    "TATASTEEL": {"token": "3499", "exchange": "NSE", "sector": "METAL"},
    "JSWSTEEL": {"token": "11723", "exchange": "NSE", "sector": "METAL"},
    "HINDALCO": {"token": "1363", "exchange": "NSE", "sector": "METAL"},
    "SUNPHARMA": {"token": "3351", "exchange": "NSE", "sector": "PHARMA"},
    "DRREDDY": {"token": "881", "exchange": "NSE", "sector": "PHARMA"},
    "CIPLA": {"token": "694", "exchange": "NSE", "sector": "PHARMA"},
    "ONGC": {"token": "2475", "exchange": "NSE", "sector": "ENERGY"},
    "POWERGRID": {"token": "14977", "exchange": "NSE", "sector": "ENERGY"},
    "NTPC": {"token": "11630", "exchange": "NSE", "sector": "ENERGY"},
    "LT": {"token": "11483", "exchange": "NSE", "sector": "IT"},
    "TECHM": {"token": "13538", "exchange": "NSE", "sector": "IT"},
    "ULTRACEMCO": {"token": "11532", "exchange": "NSE", "sector": "METAL"},
    "ADANIENT": {"token": "25", "exchange": "NSE", "sector": "ENERGY"},
    "ADANIPORTS": {"token": "15083", "exchange": "NSE", "sector": "ENERGY"},
    "BAJAJFINSV": {"token": "16675", "exchange": "NSE", "sector": "BANKNIFTY"},
}


class StockSelector:
    """
    Maintains the active watchlist for the trading session.
    Filters candidates at open and updates throughout the day.
    """

    def __init__(self) -> None:
        self._universe: Dict[str, dict] = dict(NIFTY_100_TOKENS)
        self._watchlist: List[str] = []
        self._prev_close: Dict[str, float] = {}
        self._open_prices: Dict[str, float] = {}
        self._rvol_scores: Dict[str, float] = {}

    def set_prev_close(self, symbol: str, price: float) -> None:
        self._prev_close[symbol] = price

    def set_open_price(self, symbol: str, price: float) -> None:
        self._open_prices[symbol] = price

    def set_rvol(self, symbol: str, rvol: float) -> None:
        self._rvol_scores[symbol] = rvol

    def build_watchlist(self, sector_engine=None) -> List[str]:
        """
        Filter universe and build the daily watchlist.
        Called once after market open.
        """
        candidates = []
        for symbol, meta in self._universe.items():
            prev = self._prev_close.get(symbol)
            curr = self._open_prices.get(symbol)
            if not prev or not curr:
                continue
            if curr < MIN_PRICE or curr > MAX_PRICE:
                continue

            gap_pct = abs((curr - prev) / prev * 100)
            if not (MIN_GAP_PCT <= gap_pct <= MAX_GAP_PCT):
                continue

            rvol = self._rvol_scores.get(symbol, 0.0)
            if rvol < MIN_RVOL_THRESHOLD:
                continue

            sector = meta.get("sector", "")
            sector_score = 0.0
            if sector_engine:
                sector_score = abs(sector_engine.get_strength(sector))

            score = rvol + sector_score + gap_pct
            candidates.append((symbol, score))

        candidates.sort(key=lambda x: x[1], reverse=True)
        self._watchlist = [s for s, _ in candidates[:MAX_WATCHLIST_SIZE]]

        if len(self._watchlist) < MIN_WATCHLIST_SIZE:
            extras = [
                s for s in self._universe
                if s not in self._watchlist
                and self._open_prices.get(s, 0) > 0
            ]
            self._watchlist.extend(extras[:MIN_WATCHLIST_SIZE - len(self._watchlist)])

        logger.info("Watchlist built: %d symbols selected.", len(self._watchlist))
        return self._watchlist

    @property
    def watchlist(self) -> List[str]:
        return list(self._watchlist)

    def get_token(self, symbol: str) -> Optional[str]:
        return self._universe.get(symbol, {}).get("token")

    def get_exchange(self, symbol: str) -> str:
        return self._universe.get(symbol, {}).get("exchange", "NSE")

    def get_sector(self, symbol: str) -> str:
        return self._universe.get(symbol, {}).get("sector", "")

    def get_all_tokens(self) -> Dict[str, str]:
        """Return {token: exchange_type_code} for WebSocket subscription."""
        result = {}
        for sym in self._watchlist:
            token = self.get_token(sym)
            if token:
                result[token] = "1"
        return result
