# Intraday Paper Trading Platform — Complete Project Guide

A production-grade automated paper trading platform for Indian equity markets using the Angel One SmartAPI. Fully automated from market open to close. No live orders are ever placed.

---

## Table of Contents

1. [What the Platform Does](#1-what-the-platform-does)
2. [Project Structure](#2-project-structure)
3. [Module-by-Module Reference](#3-module-by-module-reference)
4. [Data Flow: From Tick to Trade](#4-data-flow-from-tick-to-trade)
5. [The Three Trading Strategies](#5-the-three-trading-strategies)
6. [Signal Scoring System](#6-signal-scoring-system)
7. [Risk Management Rules](#7-risk-management-rules)
8. [Paper Execution and Charges](#8-paper-execution-and-charges)
9. [Database Schema](#9-database-schema)
10. [Dashboard Pages](#10-dashboard-pages)
11. [Configuration Reference](#11-configuration-reference)
12. [Daily Timeline](#12-daily-timeline)
13. [Running the Platform](#13-running-the-platform)
14. [Known Gaps and Future Work](#14-known-gaps-and-future-work)

---

## 1. What the Platform Does

Every trading day, the platform:

1. Authenticates with Angel One SmartAPI using TOTP (time-based one-time password)
2. Selects 20-30 active stocks from the NIFTY 100 / F&O universe based on gap, price, and liquidity filters
3. Subscribes to live WebSocket tick data for those stocks
4. Builds technical indicators in real time (VWAP, Anchored VWAP, CVD, RVOL, ATR, Opening Range)
5. Evaluates three trading strategies on every 5-minute candle close
6. Scores each signal across 7 dimensions and only trades signals scoring 3 or above
7. Simulates fills with realistic slippage (no real orders sent)
8. Tracks open positions tick-by-tick, applying trailing stops and target/stop exits
9. Force-exits all positions at 15:25 IST
10. Generates a full HTML performance report at 15:30 IST
11. Persists all candles, trades, and metrics to SQLite

All of this runs unattended in a single Python process using under 1 GB RAM.

---

## 2. Project Structure

```
trading-platform/
│
├── main.py                         Entry point
├── loginInfo.py                    Angel One credentials loader
├── requirements.txt                Python dependencies
│
├── config/
│   └── config.py                   ALL constants live here (80+ parameters)
│
├── core/                           Platform subsystems
│   ├── platform_engine.py          Central orchestrator — wires everything together
│   ├── auth_manager.py             SmartAPI login, TOTP, session refresh
│   ├── websocket_manager.py        Live tick subscription, auto-reconnect
│   ├── tick_processor.py           Tick normalization, 1-min and 5-min candle builder
│   ├── indicator_engine.py         Per-symbol indicator registry
│   ├── market_clock.py             IST session gating (open/signal/cutoff/exit times)
│   ├── market_regime.py            Trend/range/volatile/weak regime classifier
│   ├── sector_engine.py            Sector momentum tracker (7 sectors)
│   ├── stock_selector.py           Daily watchlist builder from NIFTY 100 universe
│   ├── risk_engine.py              Position sizing, drawdown, cooldown logic
│   └── watchdog.py                 Heartbeat monitor, force exit, memory guard
│
├── indicators/                     Stateless indicator implementations
│   ├── vwap.py                     Volume Weighted Average Price
│   ├── vwap.py (anchored)          Anchored VWAP (open/breakout/swing anchors)
│   ├── cvd.py                      Synthetic Cumulative Volume Delta
│   ├── rvol.py                     Relative Volume
│   ├── atr.py                      Average True Range (14-period)
│   └── opening_range.py            Opening Range (first 15 minutes)
│
├── strategies/
│   └── signal_engine.py            Three strategies + 7-point scoring system
│
├── execution/
│   ├── paper_engine.py             Simulated fills, position lifecycle, trailing stops
│   └── charges.py                  Brokerage, STT, GST, SEBI, stamp duty calculator
│
├── analytics/
│   ├── analytics_engine.py         Win rate, profit factor, expectancy, breakdowns
│   └── report_engine.py            End-of-day HTML report generator
│
├── database/
│   └── db_manager.py               Thread-safe SQLite access (WAL mode)
│
├── ui/
│   ├── dashboard.py                Flask app — all routes and API endpoints
│   ├── templates/                  HTML templates (base + 6 pages)
│   └── static/                     CSS (dark theme) and JavaScript (AJAX polling)
│
├── utils/
│   ├── logger.py                   Rotating file logger setup
│   └── helpers.py                  IST time, rounding, memory/CPU probes
│
├── data/
│   ├── trading.db                  SQLite database (auto-created on first run)
│   └── scrip_cache.json            Cached instrument universe from ScripMaster (auto-refreshed every 4h)
│
├── logs/                           Rotating log files (auto-created)
├── reports/                        HTML daily reports (auto-created)
│
├── MASTER_ARCHITECTURE.md          Full architecture reference
├── TECH_DEBT.md                    Known gaps and future improvements
└── README.md                       AWS deployment, DuckDNS, HTTPS guide
```

---

## 3. Module-by-Module Reference

### `config/config.py`
The single source of truth for every configurable value in the system. No other module may hardcode any number, path, or string constant. Contains 90+ parameters organised into sections: market timing, trading limits, risk, indicators, sectors, database, logging, WebSocket, SmartAPI, system health, reporting, charges, and instrument universe.

Key additions in the instrument universe section:

| Constant | Purpose |
|---|---|
| `SCRIP_MASTER_URL` | Angel One ScripMaster JSON endpoint |
| `SCRIP_MASTER_TIMEOUT_SECONDS` | HTTP timeout for the fetch (15 s) |
| `SCRIP_MASTER_CACHE_HOURS` | How long to trust the local cache (4 h) |
| `SCRIP_MASTER_CACHE_FILE` | Path to `data/scrip_cache.json` |
| `SECTOR_INDEX_TOKENS` | Dict of `{sector_name: NSE_token}` for the 6 live sector indices |

---

### `core/platform_engine.py` — The Orchestrator
`PlatformEngine` is the spine of the entire system. It:

- Instantiates every subsystem in the correct order
- Calls `auth_manager.login()` on startup — fails hard if authentication fails
- Registers `_on_candle_closed` as a callback with `TickProcessor`
- Registers `_on_tick` with `WebSocketManager`
- Schedules the daily market open (09:15 cron), report generation (15:30 cron), and GC cleanup (every 30 min)
- Implements `_on_tick`: normalizes every incoming tick symbol (strips `-EQ` and other NSE series suffixes via `normalize_symbol()`), then routes the tick — sector index ticks go directly to `sector_engine.update()` while equity ticks go through `tick_processor` → `indicator_engine` → position exit checks
- Implements `_on_candle_closed`: on every 5-minute candle, evaluates the signal engine and passes accepted signals to the paper engine
- Implements `_check_position_exits`: on every tick, checks if any open position has hit its stop, target, or trailing stop
- Implements `_force_exit_all`: called by the watchdog at 15:25 IST
- Provides `get_status()` which the Flask dashboard polls every 3 seconds

**Sector index subscription:** at market open, `_on_market_open` subscribes the six sector index tokens (`SECTOR_INDEX_TOKENS` from config) alongside the equity watchlist. A reverse map `{token → sector_name}` is built once at init so tick routing is a O(1) dict lookup.

---

### `core/auth_manager.py`
Handles the three-step Angel One login flow:

1. Generate TOTP from `TOTP_SECRET` using `pyotp`
2. Call `SmartConnect.generateSession(client_id, pin, totp)` — retries up to 3 times
3. Store `auth_token` and `feed_token` for WebSocket use

Includes `refresh_session()` for mid-day token renewal triggered by the watchdog.

---

### `core/websocket_manager.py`
Wraps `SmartWebSocketV2` from the Angel One SDK:

- Subscribes to tick mode 3 (full market depth) for all watchlist tokens
- Calls registered tick callbacks on every incoming message
- Auto-reconnects with up to 10 retries and a 5-second delay between attempts
- Skips connection entirely if the token list is empty (safe during off-hours)
- Tracks reconnect count and latency for the health dashboard

---

### `core/tick_processor.py`
Converts raw Angel One tick dictionaries into structured `Candle` objects:

- Maintains a per-symbol, per-timeframe candle buffer in memory
- When a candle's minute boundary is crossed, it "closes" the candle and calls all registered `candle_closed` callbacks
- Builds both 1-minute and 5-minute candles from the same tick stream
- Persists closed candles to the `candles` SQLite table
- Never stores raw ticks — only completed candles are written to disk

---

### `core/indicator_engine.py`
Acts as a per-symbol indicator registry. For each symbol in the watchlist it holds:

- `VWAPIndicator` (intraday, resets at 09:15)
- `AnchoredVWAP` × 3 (anchored to open, last breakout, last swing point)
- `SyntheticCVD` (Cumulative Volume Delta)
- `RVOLIndicator` (Relative Volume vs 10-day baseline)
- `ATRIndicator` (14-period Average True Range)
- `OpeningRangeIndicator` (high/low of first 15 minutes)

Each indicator exposes `.is_valid` (returns False until enough data is accumulated) and `.value`. On every tick it calls `on_tick(symbol, price, volume)`. On every candle close it calls `on_candle(candle)`.

---

### `core/market_clock.py`
All time comparisons are in IST (`Asia/Kolkata`). Exposes:

| Method | True when |
|---|---|
| `is_market_open()` | 09:15 – 15:30 IST |
| `is_signal_active()` | 09:20 – 15:30 IST |
| `is_entry_allowed()` | 09:20 – 14:45 IST |
| `is_force_exit_time()` | >= 15:25 IST |

---

### `core/market_regime.py`
Classifies the current market condition into one of four regimes each 5-minute candle:

| Regime | Condition |
|---|---|
| `trend` | ADX above 25 and directional |
| `range` | Low volatility, ADX below threshold |
| `volatile` | Intraday range exceeds 2% |
| `weak` | Market breadth below 40% advancing |

The regime is passed to the signal engine and affects position sizing:
- Trend: full size (1.0x)
- Range: 0.7x
- Volatile: 0.5x
- Weak: 0.3x

---

### `core/sector_engine.py`
Tracks momentum for 7 index proxies: BANKNIFTY, IT, AUTO, PHARMA, FMCG, METAL, ENERGY.

`is_trade_aligned(sector, direction)` returns True if the sector is trending in the same direction as the proposed trade. A BUY in a stock whose sector is declining gets penalised in the signal score.

---

### `core/stock_selector.py`
Builds the daily watchlist at 09:15 IST from the NIFTY 100 / F&O universe. Filters:

- Gap must be 0.5% to 8.0% (avoids flat opens and runaway gaps)
- Price must be Rs.100 – Rs.5000
- Previous day's traded volume must exceed 500,000 shares
- Selects 20–30 symbols, sorted by a composite score of RVOL + sector strength + gap magnitude

**Instrument universe (dynamic):** On construction, `StockSelector` calls `fetch_instrument_universe()` which:
1. Checks `data/scrip_cache.json` — if fresh (< 4 hours old), loads tokens from there instantly
2. Otherwise downloads the full Angel One ScripMaster JSON (175,000+ instruments) from `margincalculator.angelbroking.com`, filters for NSE equity spot instruments, strips the `-EQ` series suffix, and resolves tokens for the 95-symbol NIFTY 100 target list
3. Saves the result to `scrip_cache.json` for the next startup
4. If the download fails, falls back to the stale cache, then to a hardcoded safety-net of 30 blue-chips

The `SYMBOL_SECTOR_MAP` inside `stock_selector.py` is the canonical symbol → sector lookup (100+ symbols across BANKNIFTY, IT, AUTO, PHARMA, FMCG, METAL, ENERGY). This is stable and does not need to come from an API.

`normalize_symbol(s)` from `utils/helpers.py` is called on every symbol received from WebSocket ticks to strip suffixes like `-EQ`, `-BE`, `-BL` before any downstream lookup.

---

### `core/risk_engine.py`
Enforces all risk rules. Called before every trade entry and after every trade exit.

**Position sizing:**
```
risk_amount = CAPITAL × 0.5%
risk_per_share = |entry_price - stop_loss|
quantity = int(risk_amount / risk_per_share)
```
After 14:00 IST, `risk_amount` is halved.

**Drawdown halt:** If daily realized P&L drops below −2% of capital (−Rs.10,000 on Rs.5,00,000), all further entries are blocked for the rest of the day.

**Cooldown:** After 3 consecutive losing trades, a 5-minute cooldown is applied before new entries are allowed.

**Concurrent limit:** Maximum 5 open positions at any time.

---

### `core/watchdog.py`
Runs in its own daemon thread. Independently monitors:

- **Tick heartbeat:** If no tick is received for 30 seconds during market hours, it triggers a WebSocket reconnect
- **Force exit:** Fires `_force_exit_all` on `PlatformEngine` at or after 15:25 IST
- **Memory guard:** Checks RAM usage every 60 seconds; logs a warning above 700 MB and a critical alert above 900 MB, then triggers garbage collection

The watchdog continues to work even if the main trading loop has crashed.

---

## 4. Data Flow: From Tick to Trade

```
Angel One WebSocket
        |
        v
WebSocketManager._on_data()
        |
   raw tick dict
        |
        v
PlatformEngine._on_tick()
   - updates current_prices{}
   - calls indicator_engine.on_tick()      <-- VWAP, CVD updated live
   - calls _check_position_exits()          <-- stop/target/trailing checked
        |
        v
TickProcessor.process_tick()
   - accumulates ticks into 1-min candle
   - when minute boundary crossed:
        |
        v
   Candle closed (1-min)
   - persisted to SQLite candles table
   - indicator_engine.on_candle() called
   - 5-min candle accumulator updated
        |
   (every 5 minutes)
        v
   Candle closed (5-min)
   - indicator_engine.on_candle() called   <-- ATR, OR updated
        |
        v
PlatformEngine._on_candle_closed()
   - checks clock: is_signal_active()?
   - calls signal_engine.evaluate(candle)
        |
        v
SignalEngine
   - runs 3 strategies in parallel
   - scores each candidate signal (0-7)
   - returns best signal with score >= 3
        |
        v
PaperExecutionEngine.execute_signal()
   - risk_engine.can_trade()?
   - symbol already in positions?
   - simulate fill (price ± slippage)
   - compute stop and target from ATR
   - compute quantity from risk rules
   - open OpenPosition
   - persist to open_positions table
```

---

## 5. The Three Trading Strategies

All strategies are evaluated on every 5-minute candle close. If multiple strategies fire on the same symbol, the one with the highest score wins. If the best score is below 3, no trade is taken.

### Strategy 1: Trend Continuation
**Logic:** The price is above VWAP (bullish) or below VWAP (bearish) and the candle is in the same direction. Only active in `trend` or `range` regime.

```
BUY  signal: close > VWAP and close > open
SELL signal: close < VWAP and close < open
```

Best used in trending mornings where a stock is making a directional move with the market's structure.

---

### Strategy 2: Opening Range Breakout (ORB)
**Logic:** The first 15 minutes define the Opening Range (OR high and OR low). A 5-minute candle that closes outside this range signals a breakout.

```
BUY  signal: close > OR_high  (bullish breakout)
SELL signal: close < OR_low   (bearish breakdown)
```

The range is locked after 09:30 IST and remains valid for the rest of the session. This is one of the most reliable intraday setups in Indian markets.

---

### Strategy 3: Mean Reversion
**Logic:** Only active in `range` regime. A price that has moved more than 1.5× ATR from VWAP with a CVD divergence (volume flow is reversing) signals a reversion trade.

```
BUY  signal: price < VWAP - 1.5×ATR  and  CVD slope > 0 (buying pressure returning)
SELL signal: price > VWAP + 1.5×ATR  and  CVD slope < 0 (selling pressure returning)
```

---

## 6. Signal Scoring System

Every candidate signal is scored across 7 independent dimensions. A minimum score of 3 is required to place a trade.

| Dimension | Points | Condition |
|---|---|---|
| VWAP alignment | +1 | Price on correct side of intraday VWAP |
| Anchored VWAP alignment | +1 | Price on correct side of open-anchored VWAP |
| CVD confirmation | +1 | Cumulative Volume Delta agrees with direction |
| RVOL threshold | +1 | Relative Volume >= 1.2× baseline (active stock) |
| Sector alignment | +1 | Stock's sector index is moving in same direction |
| Trend regime | +1 | Current market regime is classified as "trend" |
| Strategy bonus | implicit | (score starts at 0; strategy conditions must pass first) |

**Maximum possible score: 6** (the 7th point in the original concept is the base trade setup itself, not additive).

A score of 3 means at least 3 independent conditions confirm the trade. A score of 5+ is a high-conviction trade.

---

## 7. Risk Management Rules

All rules are enforced by `RiskEngine`. They are checked in order:

1. **Daily halt** — if daily realized P&L <= −Rs.10,000 (−2% of Rs.5,00,000 capital), no new trades for the rest of the day
2. **Cooldown** — after 3 consecutive losses, 5-minute pause before re-entering
3. **Concurrent positions** — maximum 5 open positions simultaneously
4. **Entry cutoff** — no new entries after 14:45 IST
5. **Time-based size reduction** — after 14:00 IST, position size is halved

**Stop loss:** Entry price ± 1.5× ATR  
**Target:** Entry price ± 3.0× ATR (risk:reward = 1:2)  
**Trailing stop:** Activates once price moves 1% in your favour; trails at 0.5% distance from current price

---

## 8. Paper Execution and Charges

### Slippage Simulation
Every fill — both entry and exit — adds random slippage of 0 to 2 ticks (0 to Rs.0.10 per share):

```python
noise = random.uniform(0, 2 × 0.05)   # 0 to Rs.0.10
BUY  filled_price = signal_price + noise   # you pay more
SELL filled_price = signal_price - noise   # you receive less
```

### Charges Calculation
Each completed trade deducts all real Indian equity charges:

| Charge | Rate | Applied On |
|---|---|---|
| Brokerage | Rs.20 flat per leg = Rs.40 round trip | Fixed |
| STT (Securities Transaction Tax) | 0.025% | Sell-side turnover only |
| Exchange Transaction Charges | 0.00345% | Total turnover |
| GST | 18% | On brokerage + exchange charges |
| SEBI Charges | Rs.10 per crore of turnover | Total turnover |
| Stamp Duty | 0.003% | Buy-side value only |

Net P&L = Gross P&L − Total Charges

---

## 9. Database Schema

All data is stored in `data/trading.db` (SQLite, WAL mode).

### `trades` — completed trades
| Column | Type | Description |
|---|---|---|
| trade_id | TEXT | Unique ID (symbol + timestamp hash) |
| symbol | TEXT | Trading symbol e.g. RELIANCE |
| direction | TEXT | BUY or SELL |
| entry_price | REAL | Simulated fill price on entry |
| exit_price | REAL | Simulated fill price on exit |
| quantity | INTEGER | Number of shares |
| entry_time | TEXT | IST datetime |
| exit_time | TEXT | IST datetime |
| stop_loss | REAL | Initial stop loss level |
| target | REAL | Profit target level |
| strategy | TEXT | trend_continuation / opening_range_breakout / mean_reversion |
| score | INTEGER | Signal score at time of entry (0–6) |
| gross_pnl | REAL | P&L before charges |
| charges | REAL | Total transaction charges |
| net_pnl | REAL | P&L after charges |
| exit_reason | TEXT | stop_loss / target / trailing_stop / force_exit_eod |
| sector | TEXT | Stock's sector |
| regime | TEXT | Market regime at time of trade |

### `open_positions` — live positions
Mirrors the in-memory `OpenPosition` objects. Cleared when a position is closed.

| Column | Description |
|---|---|
| trade_id | Unique ID |
| symbol | Trading symbol |
| direction | BUY or SELL |
| entry_price | Fill price |
| quantity | Shares |
| stop_loss | Current stop level |
| target | Profit target |
| trailing_stop | Active trailing stop (NULL until activated) |
| current_price | Last tick price |
| unrealized_pnl | Current open P&L |
| entry_time | IST entry time |
| strategy | Which strategy fired |
| score | Signal score |

### `candles` — OHLCV data
Stores completed 1-minute and 5-minute candles for all watchlist symbols. Indexed on `(symbol, timeframe)` and `timestamp`.

### `daily_summary` — one row per day
Win rate, profit factor, total charges, net P&L, max drawdown, best and worst trade.

### `system_health` — live system metrics
WebSocket status, latency, reconnect count, memory MB, CPU%, processing lag.

### `logs` — structured log entries
All WARNING and above log messages written to the DB for the dashboard Logs page.

---

## 10. Dashboard Pages

The Flask dashboard runs on port 5000 and polls its own API endpoints every 3 seconds via AJAX. No page reloads needed.

### Dashboard (/)
- Market regime badge
- Live P&L (realized + unrealized)
- WebSocket connection status
- Sector strength table (7 sectors, momentum direction)
- Open positions summary
- Risk status (drawdown %, cooldown countdown, trading halted indicator)

### Positions (/positions)
Live table of all open positions with:
symbol, direction, entry price, current price, quantity, unrealized P&L, stop loss, target, trailing stop, strategy, score, entry time

### Trades (/trades)
Table of all completed trades for the session:
symbol, direction, entry/exit price, quantity, gross P&L, charges, net P&L, exit reason, strategy, score, duration

### Analytics (/analytics)
- Session summary: total trades, win rate, profit factor, expectancy, max drawdown
- Breakdown by strategy (win rate per strategy)
- Breakdown by sector
- Breakdown by hour of day

### Logs (/logs)
Live scrolling log viewer, last 200 lines, filterable by log level. Reads from the `logs` SQLite table.

### Health (/health)
System metrics: WebSocket status, latency, reconnect count, memory usage (MB), CPU %, API failure count, processing lag.

---

## 11. Configuration Reference

All values in `config/config.py`. Key parameters you may want to adjust:

| Parameter | Default | What it controls |
|---|---|---|
| `CAPITAL` | 500,000 | Paper trading capital in Rs. |
| `MAX_DAILY_DRAWDOWN_PCT` | 2.0 | Halt trading after losing this % of capital |
| `PER_TRADE_RISK_PCT` | 0.5 | Risk this % of capital per trade |
| `MAX_CONCURRENT_POSITIONS` | 5 | Never hold more than this many open trades |
| `CONSECUTIVE_LOSS_LIMIT` | 3 | Trigger cooldown after this many losses in a row |
| `LOSS_COOLDOWN_SECONDS` | 300 | 5-minute cooldown after hitting loss limit |
| `ATR_STOP_MULTIPLIER` | 1.5 | Stop loss distance = ATR × this |
| `ATR_TARGET_MULTIPLIER` | 3.0 | Target distance = ATR × this (1:2 R:R) |
| `MIN_TRADE_SCORE` | 3 | Minimum signal score to place a trade |
| `MIN_RVOL_THRESHOLD` | 1.2 | Stock must be 1.2× its average volume |
| `MAX_WATCHLIST_SIZE` | 30 | Maximum stocks to watch per day |
| `OPENING_RANGE_MINUTES` | 15 | First N minutes define the Opening Range |
| `NEW_ENTRY_CUTOFF_TIME` | 14:45 | No new entries after this IST time |
| `FORCE_EXIT_TIME` | 15:25 | Force close everything at this IST time |
| `DASHBOARD_REFRESH_INTERVAL_MS` | 3000 | How often the dashboard polls for new data |

---

## 12. Daily Timeline

```
08:55 IST   Platform starts (python main.py)
            - SmartAPI TOTP login
            - Database schema initialised
            - Flask dashboard starts on port 5000
            - Watchdog thread starts
            - Scheduler starts

09:15 IST   Market open (APScheduler cron job fires)
            - Risk engine reset
            - All indicators reset
            - Stock selector builds watchlist (20–30 symbols)
            - WebSocket subscribes to all tokens
            - Indicators begin warming up

09:20 IST   Signal window opens
            - Signal engine begins evaluating 5-min candles
            - Trades may now be entered

09:30 IST   Opening Range locked for all symbols
            - ORB strategy becomes active

14:00 IST   Position size reduced to 50%

14:45 IST   New entry cutoff
            - Existing positions continue to be managed
            - No new entries

15:25 IST   Force exit (watchdog fires independently of main loop)
            - All open positions closed at last known price

15:30 IST   End of day report (APScheduler cron job)
            - Full HTML report written to reports/YYYY-MM-DD.html
            - Daily summary written to SQLite

Every 30m   Garbage collection run (memory management)
```

---

## 13. Running the Platform

### Requirements
Python 3.11+ and the packages in `requirements.txt`. Key dependencies:
- `smartapi-python` — Angel One SDK
- `logzero` — must be installed separately (transitive dependency not auto-resolved)
- `flask` — dashboard
- `apscheduler` — scheduled jobs
- `pyotp` — TOTP generation
- `pytz` — IST timezone handling
- `psutil` — memory/CPU monitoring

### First-time setup
```bash
cd trading-platform
pip install -r requirements.txt
pip install logzero      # required separately
```

### Required environment secrets
Set these as environment variables (Replit Secrets or a `.env` file):

| Variable | Description |
|---|---|
| `API_KEY` | Angel One API key |
| `CLIENT_ID` | Angel One client ID |
| `PIN` | Angel One login PIN |
| `TOTP_SECRET` | Base32 TOTP secret (from Angel One TOTP setup) |
| `SECRET_KEY` | Angel One secret key |
| `APP_PASS` | Angel One app password |

### Starting the platform
```bash
cd trading-platform
python main.py
```

Dashboard is available at `http://localhost:5000`

### Production (AWS)
Replace Flask dev server with gunicorn:
```bash
gunicorn -w 1 -b 0.0.0.0:5000 "ui.dashboard:create_app(engine)" --timeout 120
```
See `README.md` for the full AWS Free Tier deployment guide including DuckDNS, Nginx, and Certbot HTTPS setup.

---

## 14. Known Gaps and Future Work

See `TECH_DEBT.md` for the complete list.

**Resolved:**
- ~~Hardcoded token map~~ — `stock_selector.py` now fetches the ScripMaster JSON dynamically, caches it, and falls back gracefully
- ~~Sector strength not live~~ — sector index tokens are subscribed at market open; every incoming index tick is routed directly to `sector_engine.update()`

**Remaining before live trading:**
- Historical RVOL baseline (10-day average) is not pre-loaded from the DB — RVOL is unreliable on the first day of running
- 4 symbols (`TATAMOTORS`, `LTIM`, `MCDOWELL-N`, `ZOMATO`) have name mismatches in the current ScripMaster (covered by hardcoded fallback for TATAMOTORS; the others are absent from the universe)

**Nice to have:**
- Replay engine (simulate a past day from stored candles)
- Telegram/email alert on signal or daily report
- Live-trading engine (mirror of paper_engine but calling `SmartConnect.placeOrder()`)
- Dashboard authentication (currently open, fine for local use)
- Multi-day analytics and equity curve visualisation
