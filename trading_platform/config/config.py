"""
Centralized configuration for the intraday paper trading platform.
ALL configurable values live here. No module may hardcode any constant.
"""

import os
from datetime import time

# ==================================================
# MARKET CONFIGURATION
# ==================================================

TIMEZONE = "Asia/Kolkata"

MARKET_OPEN_TIME = time(9, 15)
SIGNAL_START_TIME = time(9, 20)
NEW_ENTRY_CUTOFF_TIME = time(14, 45)
FORCE_EXIT_TIME = time(15, 25)
REPORT_GENERATION_TIME = time(15, 30)
MARKET_CLOSE_TIME = time(15, 30)

OPENING_RANGE_MINUTES = 15

# ==================================================
# TRADING CONFIGURATION
# ==================================================

MAX_WATCHLIST_SIZE = 30
MIN_WATCHLIST_SIZE = 20

CANDLE_TIMEFRAMES = [1, 5]

MAX_CANDLE_HISTORY_1MIN = 390
MAX_CANDLE_HISTORY_5MIN = 78

# ==================================================
# RISK MANAGEMENT CONFIGURATION
# ==================================================

CAPITAL = 500_000.0

MAX_DAILY_DRAWDOWN_PCT = 2.0
PER_TRADE_RISK_PCT = 0.5
MAX_CONCURRENT_POSITIONS = 5

LOSS_COOLDOWN_SECONDS = 300
CONSECUTIVE_LOSS_LIMIT = 3

MIN_TRADE_SCORE = 3

ATR_STOP_MULTIPLIER = 1.5
ATR_TARGET_MULTIPLIER = 3.0

TRAILING_STOP_ACTIVATION_PCT = 1.0
TRAILING_STOP_DISTANCE_PCT = 0.5

MIN_SPREAD_PCT = 0.05
MAX_SPREAD_PCT = 0.5

MIN_RVOL_THRESHOLD = 1.2

ADAPTIVE_SIZING_TREND_FACTOR = 1.0
ADAPTIVE_SIZING_RANGE_FACTOR = 0.7
ADAPTIVE_SIZING_VOLATILE_FACTOR = 0.5
ADAPTIVE_SIZING_WEAK_FACTOR = 0.3

TIME_RISK_REDUCTION_START = time(14, 0)
TIME_RISK_REDUCTION_FACTOR = 0.5

# ==================================================
# INDICATOR CONFIGURATION
# ==================================================

VWAP_RESET_AT_OPEN = True

AWVAP_ANCHOR_MODES = ["open", "breakout", "swing"]

CVD_UPTICK_WEIGHT = 1.0
CVD_DOWNTICK_WEIGHT = 1.0
CVD_BUFFER_SIZE = 100

RVOL_LOOKBACK_DAYS = 10
RVOL_PERIOD_MINUTES = 30

ATR_PERIOD = 14

OPENING_RANGE_PERIOD_MINUTES = 15

# ==================================================
# MARKET REGIME CONFIGURATION
# ==================================================

REGIME_TREND_ADX_THRESHOLD = 25.0
REGIME_VOLATILE_RANGE_PCT = 2.0
REGIME_WEAK_BREADTH_THRESHOLD = 40.0

REGIME_LABELS = ["trend", "range", "volatile", "weak"]

# ==================================================
# SECTOR CONFIGURATION
# ==================================================

TRACKED_SECTORS = ["BANKNIFTY", "IT", "AUTO", "PHARMA", "FMCG", "METAL", "ENERGY"]

SECTOR_STRENGTH_LOOKBACK_MINUTES = 30

SECTOR_SYMBOLS = {
    "BANKNIFTY": "BANKNIFTY",
    "IT": "NIFTYIT",
    "AUTO": "NIFTYAUTO",
    "PHARMA": "NIFTYPHARMA",
    "FMCG": "NIFTYFMCG",
    "METAL": "NIFTYMETAL",
    "ENERGY": "NIFTYENERGY",
}

# ==================================================
# STOCK SELECTION CONFIGURATION
# ==================================================

MIN_GAP_PCT = 0.5
MAX_GAP_PCT = 8.0

MIN_PRICE = 100.0
MAX_PRICE = 5000.0

MIN_LIQUIDITY_VOLUME = 500_000

# ==================================================
# DATABASE CONFIGURATION
# ==================================================

SQLITE_DB_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "trading.db")

DB_PRAGMA_JOURNAL_MODE = "WAL"
DB_PRAGMA_CACHE_SIZE = -8000
DB_PRAGMA_SYNCHRONOUS = "NORMAL"

# ==================================================
# LOGGING CONFIGURATION
# ==================================================

LOG_FOLDER = os.path.join(os.path.dirname(__file__), "..", "logs")
LOG_LEVEL = "INFO"
LOG_MAX_BYTES = 5 * 1024 * 1024
LOG_BACKUP_COUNT = 5
LOG_FORMAT = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
LOG_DATE_FORMAT = "%Y-%m-%d %H:%M:%S"

# ==================================================
# DASHBOARD CONFIGURATION
# ==================================================

DASHBOARD_HOST = "0.0.0.0"
DASHBOARD_PORT = int(os.getenv("PORT", 5000))
DASHBOARD_DEBUG = False
DASHBOARD_REFRESH_INTERVAL_MS = 3000
DASHBOARD_MAX_LOG_LINES = 200

# ==================================================
# WEBSOCKET CONFIGURATION
# ==================================================

WEBSOCKET_RETRY_LIMIT = 10
WEBSOCKET_RETRY_DELAY_SECONDS = 5
HEARTBEAT_TIMEOUT_SECONDS = 30
WEBSOCKET_PING_INTERVAL_SECONDS = 20

# ==================================================
# SMARTAPI CONFIGURATION
# ==================================================

SMARTAPI_BASE_URL = "https://apiconnect.angelone.in"
SMARTAPI_TIMEOUT_SECONDS = 10
SMARTAPI_MAX_RETRIES = 3
SMARTAPI_RETRY_DELAY_SECONDS = 2

# ==================================================
# SYSTEM HEALTH CONFIGURATION
# ==================================================

MEMORY_WARNING_THRESHOLD_MB = 700
MEMORY_CRITICAL_THRESHOLD_MB = 900
CPU_WARNING_THRESHOLD_PCT = 80.0
HEALTH_CHECK_INTERVAL_SECONDS = 60

# ==================================================
# REPORTING CONFIGURATION
# ==================================================

REPORT_FOLDER = os.path.join(os.path.dirname(__file__), "..", "reports")
REPORT_FORMAT = "html"

# ==================================================
# INSTRUMENT UNIVERSE CONFIGURATION
# ==================================================

SCRIP_MASTER_URL = "https://margincalculator.angelbroking.com/OpenAPI_File/files/OpenAPIScripMaster.json"
SCRIP_MASTER_TIMEOUT_SECONDS = 15
SCRIP_MASTER_CACHE_HOURS = 4
SCRIP_MASTER_CACHE_FILE = os.path.join(os.path.dirname(__file__), "..", "data", "scrip_cache.json")

# Known stable NSE index tokens for sector index live feed.
# These are Angel One NSE index tokens and do not change.
SECTOR_INDEX_TOKENS: dict = {
    "BANKNIFTY": "26009",
    "IT":        "26033",
    "AUTO":      "26037",
    "PHARMA":    "26029",
    "FMCG":      "26035",
    "METAL":     "26034",
}

# ==================================================
# REPLAY ENGINE CONFIGURATION
# ==================================================

REPLAY_SPEED_MULTIPLIER = 10
REPLAY_CANDLE_DELAY_MS = 100

# ==================================================
# SCREENSHOT ENGINE CONFIGURATION
# ==================================================

SCREENSHOT_FOLDER = os.path.join(os.path.dirname(__file__), "..", "data", "screenshots")
SCREENSHOT_ENABLED = False

# ==================================================
# CHARGES CONFIGURATION
# ==================================================

BROKERAGE_PER_ORDER = 20.0
STT_INTRADAY_PCT = 0.025
EXCHANGE_TXN_PCT = 0.00345
GST_PCT = 18.0
SEBI_CHARGES_PER_CRORE = 10.0
STAMP_DUTY_PCT = 0.003
