"""
Stock Selection Engine.
Fetches the instrument universe dynamically from the Angel One ScripMaster JSON,
filters to the NIFTY 100 / F&O trading universe, and builds a daily watchlist
based on gap, price, liquidity, RVOL, and sector strength.

Falls back to a hardcoded token map if the remote fetch fails.
"""

import json
import os
import time
from typing import Dict, List, Optional

import requests

from config.config import (
    MAX_WATCHLIST_SIZE,
    MIN_WATCHLIST_SIZE,
    MIN_GAP_PCT,
    MAX_GAP_PCT,
    MIN_PRICE,
    MAX_PRICE,
    MIN_LIQUIDITY_VOLUME,
    MIN_RVOL_THRESHOLD,
    SCRIP_MASTER_URL,
    SCRIP_MASTER_TIMEOUT_SECONDS,
    SCRIP_MASTER_CACHE_HOURS,
    SCRIP_MASTER_CACHE_FILE,
)
from utils.helpers import normalize_symbol
from utils.logger import get_logger

logger = get_logger("stock_selector")


# ---------------------------------------------------------------------------
# Symbol-to-sector mapping.  This is the stable part — sector membership
# for large-caps rarely changes.  Token IDs are fetched dynamically.
# ---------------------------------------------------------------------------
SYMBOL_SECTOR_MAP: Dict[str, str] = {
    # Banking & Financial Services  →  BANKNIFTY sector
    "HDFCBANK":   "BANKNIFTY",
    "ICICIBANK":  "BANKNIFTY",
    "AXISBANK":   "BANKNIFTY",
    "SBIN":       "BANKNIFTY",
    "KOTAKBANK":  "BANKNIFTY",
    "BAJFINANCE": "BANKNIFTY",
    "BAJAJFINSV": "BANKNIFTY",
    "INDUSINDBK": "BANKNIFTY",
    "BANDHANBNK": "BANKNIFTY",
    "BANKBARODA": "BANKNIFTY",
    "PNB":        "BANKNIFTY",
    "FEDERALBNK": "BANKNIFTY",
    "HDFCLIFE":   "BANKNIFTY",
    "SBILIFE":    "BANKNIFTY",
    "ICICIGI":    "BANKNIFTY",
    "CHOLAFIN":   "BANKNIFTY",
    "MUTHOOTFIN": "BANKNIFTY",
    "DLF":        "BANKNIFTY",

    # Information Technology  →  IT sector
    "TCS":        "IT",
    "INFY":       "IT",
    "HCLTECH":    "IT",
    "WIPRO":      "IT",
    "TECHM":      "IT",
    "LTIM":       "IT",
    "MPHASIS":    "IT",
    "COFORGE":    "IT",
    "PERSISTENT": "IT",
    "LT":         "IT",
    "NAUKRI":     "IT",
    "BHARTIARTL": "IT",
    "SIEMENS":    "IT",
    "HAVELLS":    "IT",
    "ABB":        "IT",
    "BEL":        "IT",

    # Automobile  →  AUTO sector
    "MARUTI":     "AUTO",
    "TATAMOTORS": "AUTO",
    "BAJAJ-AUTO": "AUTO",
    "HEROMOTOCO": "AUTO",
    "EICHERMOT":  "AUTO",
    "M&M":        "AUTO",
    "TVSMOTOR":   "AUTO",
    "ASHOKLEY":   "AUTO",
    "BALKRISIND": "AUTO",
    "BOSCHLTD":   "AUTO",
    "MOTHERSON":  "AUTO",

    # Pharmaceuticals  →  PHARMA sector
    "SUNPHARMA":  "PHARMA",
    "DRREDDY":    "PHARMA",
    "CIPLA":      "PHARMA",
    "DIVISLAB":   "PHARMA",
    "AUROPHARMA": "PHARMA",
    "TORNTPHARM": "PHARMA",
    "LUPIN":      "PHARMA",
    "APOLLOHOSP": "PHARMA",
    "ALKEM":      "PHARMA",
    "BIOCON":     "PHARMA",

    # FMCG / Consumer  →  FMCG sector
    "HINDUNILVR": "FMCG",
    "ITC":        "FMCG",
    "NESTLEIND":  "FMCG",
    "BRITANNIA":  "FMCG",
    "TATACONSUM": "FMCG",
    "GODREJCP":   "FMCG",
    "DABUR":      "FMCG",
    "COLPAL":     "FMCG",
    "MCDOWELL-N": "FMCG",
    "UBL":        "FMCG",
    "MARICO":     "FMCG",
    "ASIANPAINT": "FMCG",
    "TITAN":      "FMCG",
    "BERGEPAINT": "FMCG",
    "PIDILITIND": "FMCG",
    "ZOMATO":     "FMCG",

    # Metals & Mining  →  METAL sector
    "TATASTEEL":  "METAL",
    "JSWSTEEL":   "METAL",
    "HINDALCO":   "METAL",
    "VEDL":       "METAL",
    "SAIL":       "METAL",
    "NMDC":       "METAL",
    "COALINDIA":  "METAL",
    "JINDALSTEL": "METAL",
    "ULTRACEMCO": "METAL",
    "GRASIM":     "METAL",
    "AMBUJACEM":  "METAL",

    # Energy & Power  →  ENERGY sector
    "RELIANCE":   "ENERGY",
    "ONGC":       "ENERGY",
    "BPCL":       "ENERGY",
    "IOC":        "ENERGY",
    "GAIL":       "ENERGY",
    "NTPC":       "ENERGY",
    "POWERGRID":  "ENERGY",
    "ADANIGREEN": "ENERGY",
    "TATAPOWER":  "ENERGY",
    "ADANIENT":   "ENERGY",
    "ADANIPORTS": "ENERGY",
    "IRCTC":      "ENERGY",
}

# The full set of symbols we want to find in ScripMaster.
NIFTY_100_SYMBOLS: frozenset = frozenset(SYMBOL_SECTOR_MAP.keys())


# ---------------------------------------------------------------------------
# Hardcoded fallback token map.
# Used only when the ScripMaster fetch AND the local cache both fail.
# Sourced from the Angel One ScripMaster as of Q1 2025 — may drift over time.
# ---------------------------------------------------------------------------
_HARDCODED_TOKENS: Dict[str, str] = {
    "RELIANCE":   "2885",
    "TCS":        "11536",
    "HDFCBANK":   "1333",
    "INFY":       "1594",
    "ICICIBANK":  "4963",
    "HINDUNILVR": "1394",
    "ITC":        "1660",
    "SBIN":       "3045",
    "BAJFINANCE": "317",
    "AXISBANK":   "5900",
    "KOTAKBANK":  "1922",
    "WIPRO":      "3787",
    "HCLTECH":    "1363",
    "TATAMOTORS": "3456",
    "MARUTI":     "10999",
    "TATASTEEL":  "3499",
    "JSWSTEEL":   "11723",
    "SUNPHARMA":  "3351",
    "DRREDDY":    "881",
    "CIPLA":      "694",
    "ONGC":       "2475",
    "POWERGRID":  "14977",
    "NTPC":       "11630",
    "LT":         "11483",
    "TECHM":      "13538",
    "ULTRACEMCO": "11532",
    "ADANIENT":   "25",
    "ADANIPORTS": "15083",
    "BAJAJFINSV": "16675",
    "COALINDIA":  "20374",
}


# ---------------------------------------------------------------------------
# ScripMaster fetch and cache logic
# ---------------------------------------------------------------------------

def _is_cache_fresh(cache_path: str) -> bool:
    """Return True if the cache file exists and is younger than SCRIP_MASTER_CACHE_HOURS."""
    if not os.path.exists(cache_path):
        return False
    age_seconds = time.time() - os.path.getmtime(cache_path)
    return age_seconds < SCRIP_MASTER_CACHE_HOURS * 3600


def _load_cache(cache_path: str) -> Optional[Dict[str, dict]]:
    """Load the previously saved universe from the JSON cache file."""
    try:
        with open(cache_path, "r") as f:
            data = json.load(f)
        logger.info("ScripMaster: loaded %d symbols from local cache.", len(data))
        return data
    except Exception as exc:
        logger.warning("ScripMaster cache load failed: %s", exc)
        return None


def _save_cache(cache_path: str, universe: Dict[str, dict]) -> None:
    """Persist the universe dict to the JSON cache file."""
    try:
        os.makedirs(os.path.dirname(cache_path), exist_ok=True)
        with open(cache_path, "w") as f:
            json.dump(universe, f)
        logger.info("ScripMaster: saved %d symbols to cache.", len(universe))
    except Exception as exc:
        logger.warning("ScripMaster cache save failed: %s", exc)


def fetch_instrument_universe() -> Dict[str, dict]:
    """
    Build the trading universe by fetching the Angel One ScripMaster JSON.

    Returns a dict keyed by clean symbol (without -EQ suffix):
        {
            "RELIANCE": {"token": "2885", "exchange": "NSE", "sector": "ENERGY"},
            ...
        }

    Resolution order:
      1. Remote ScripMaster JSON (cached for SCRIP_MASTER_CACHE_HOURS hours)
      2. Local JSON cache (if fetch fails but cache exists)
      3. Hardcoded token map (last resort)
    """
    cache_path = os.path.abspath(SCRIP_MASTER_CACHE_FILE)

    # Use the cache if it is fresh enough.
    if _is_cache_fresh(cache_path):
        cached = _load_cache(cache_path)
        if cached:
            return cached

    # Try fetching from the remote URL.
    try:
        logger.info("ScripMaster: fetching from %s ...", SCRIP_MASTER_URL)
        resp = requests.get(SCRIP_MASTER_URL, timeout=SCRIP_MASTER_TIMEOUT_SECONDS)
        resp.raise_for_status()
        raw_list = resp.json()
        universe = _parse_scrip_master(raw_list)
        _save_cache(cache_path, universe)
        logger.info(
            "ScripMaster: %d target symbols resolved from %d instruments.",
            len(universe), len(raw_list),
        )
        return universe

    except Exception as exc:
        logger.warning("ScripMaster fetch failed: %s — trying cache.", exc)

    # Remote failed — try any existing (possibly stale) cache.
    cached = _load_cache(cache_path)
    if cached:
        logger.warning("ScripMaster: using stale cache (%d symbols).", len(cached))
        return cached

    # Last resort: hardcoded fallback.
    logger.error(
        "ScripMaster: all sources failed. Falling back to hardcoded token map (%d symbols).",
        len(_HARDCODED_TOKENS),
    )
    return _build_fallback_universe()


def _parse_scrip_master(raw_list: list) -> Dict[str, dict]:
    """
    Parse the full ScripMaster JSON array and return only the symbols
    that appear in NIFTY_100_SYMBOLS.

    ScripMaster entry example:
        {"token": "2885", "symbol": "RELIANCE-EQ", "name": "RELIANCE INDUSTRIES LTD",
         "expiry": "", "exch_seg": "NSE", "lotsize": "1", ...}
    """
    # Build a lookup: clean_symbol -> token for all NSE equity spot instruments.
    scrip_lookup: Dict[str, str] = {}
    for entry in raw_list:
        if entry.get("exch_seg") != "NSE":
            continue
        if entry.get("expiry", "") != "":
            continue
        raw_sym = entry.get("symbol", "")
        clean = normalize_symbol(raw_sym)
        token = entry.get("token", "")
        if clean and token:
            scrip_lookup[clean] = token

    universe: Dict[str, dict] = {}
    missing: List[str] = []

    for symbol in NIFTY_100_SYMBOLS:
        token = scrip_lookup.get(symbol)
        if token:
            universe[symbol] = {
                "token": token,
                "exchange": "NSE",
                "sector": SYMBOL_SECTOR_MAP.get(symbol, ""),
            }
        else:
            missing.append(symbol)

    if missing:
        logger.warning(
            "ScripMaster: %d symbols not found in scrip master: %s",
            len(missing), missing,
        )
        # Fill missing from hardcoded fallback so we still have as many as possible.
        for sym in missing:
            if sym in _HARDCODED_TOKENS:
                universe[sym] = {
                    "token": _HARDCODED_TOKENS[sym],
                    "exchange": "NSE",
                    "sector": SYMBOL_SECTOR_MAP.get(sym, ""),
                }

    return universe


def _build_fallback_universe() -> Dict[str, dict]:
    """Build the universe dict entirely from the hardcoded fallback map."""
    return {
        sym: {
            "token": token,
            "exchange": "NSE",
            "sector": SYMBOL_SECTOR_MAP.get(sym, ""),
        }
        for sym, token in _HARDCODED_TOKENS.items()
    }


# ---------------------------------------------------------------------------
# StockSelector
# ---------------------------------------------------------------------------

class StockSelector:
    """
    Maintains the active watchlist for the trading session.

    On construction it fetches (or loads from cache) the full instrument
    universe.  `build_watchlist()` is called once at 09:15 IST to filter
    that universe down to 20-30 tradeable stocks for the day.
    """

    def __init__(self) -> None:
        self._universe: Dict[str, dict] = fetch_instrument_universe()
        self._watchlist: List[str] = []
        self._prev_close: Dict[str, float] = {}
        self._open_prices: Dict[str, float] = {}
        self._rvol_scores: Dict[str, float] = {}

    def set_prev_close(self, symbol: str, price: float) -> None:
        self._prev_close[normalize_symbol(symbol)] = price

    def set_open_price(self, symbol: str, price: float) -> None:
        self._open_prices[normalize_symbol(symbol)] = price

    def set_rvol(self, symbol: str, rvol: float) -> None:
        self._rvol_scores[normalize_symbol(symbol)] = rvol

    def build_watchlist(self, sector_engine=None) -> List[str]:
        """
        Filter the universe and build the daily watchlist.
        Called once after market open at 09:15 IST.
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
            self._watchlist.extend(extras[: MIN_WATCHLIST_SIZE - len(self._watchlist)])

        logger.info("Watchlist built: %d symbols selected.", len(self._watchlist))
        return self._watchlist

    def reload_universe(self) -> None:
        """
        Force a fresh ScripMaster fetch, bypassing the time-based cache check.
        Useful for a manual refresh mid-session if tokens appear to have drifted.
        """
        cache_path = os.path.abspath(SCRIP_MASTER_CACHE_FILE)
        if os.path.exists(cache_path):
            try:
                os.remove(cache_path)
            except OSError:
                pass
        self._universe = fetch_instrument_universe()
        logger.info("Universe reloaded: %d symbols.", len(self._universe))

    @property
    def watchlist(self) -> List[str]:
        return list(self._watchlist)

    @property
    def universe_size(self) -> int:
        return len(self._universe)

    def get_token(self, symbol: str) -> Optional[str]:
        return self._universe.get(normalize_symbol(symbol), {}).get("token")

    def get_exchange(self, symbol: str) -> str:
        return self._universe.get(normalize_symbol(symbol), {}).get("exchange", "NSE")

    def get_sector(self, symbol: str) -> str:
        return self._universe.get(normalize_symbol(symbol), {}).get("sector", "")

    def get_all_tokens(self) -> Dict[str, str]:
        """Return {token: exchange_type_code} for WebSocket subscription.
        Exchange type code '1' = NSE equity."""
        result = {}
        for sym in self._watchlist:
            token = self.get_token(sym)
            if token:
                result[token] = "1"
        return result
