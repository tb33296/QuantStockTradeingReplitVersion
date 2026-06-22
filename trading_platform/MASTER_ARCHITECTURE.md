# MASTER ARCHITECTURE

## Project: Intraday Paper Trading Platform

## Folder Structure

```
trading-platform/
├── config/
│   └── config.py              # ALL constants and configurable values
├── core/
│   ├── auth_manager.py        # SmartAPI login and session management
│   ├── websocket_manager.py   # WebSocket feed with auto-reconnect
│   ├── tick_processor.py      # Tick normalization and candle building
│   ├── market_clock.py        # IST time gating for market sessions
│   ├── market_regime.py       # Regime classification (trend/range/volatile/weak)
│   ├── sector_engine.py       # Sector strength tracking
│   ├── stock_selector.py      # Daily watchlist builder
│   ├── risk_engine.py         # Risk rules and position sizing
│   ├── indicator_engine.py    # Per-symbol indicator routing
│   ├── watchdog.py            # Heartbeat, memory, forced exit monitor
│   └── platform_engine.py    # Central orchestrator
├── indicators/
│   ├── vwap.py               # Session VWAP and Anchored VWAP
│   ├── cvd.py                # Synthetic CVD (uptick/downtick)
│   ├── rvol.py               # Relative Volume
│   ├── atr.py                # Average True Range (Wilder)
│   └── opening_range.py      # Opening Range High/Low
├── strategies/
│   └── signal_engine.py      # Signal scoring and all strategies
├── execution/
│   ├── paper_engine.py       # Paper fill simulation and trade lifecycle
│   └── charges.py            # Brokerage, STT, GST, SEBI charges
├── analytics/
│   ├── analytics_engine.py   # Performance metrics computation
│   └── report_engine.py      # HTML end-of-day report generation
├── database/
│   └── db_manager.py         # SQLite connection, schema, and queries
├── ui/
│   ├── dashboard.py          # Flask app with all routes
│   ├── templates/            # Jinja2 HTML templates
│   └── static/               # CSS and vanilla JS
├── utils/
│   ├── logger.py             # Rotating log setup
│   └── helpers.py            # IST time, memory, formatting utilities
├── data/                     # SQLite DB, scrip_cache.json, screenshots
├── logs/                     # Rotating log files
├── reports/                  # HTML daily reports
├── tests/                    # Test scripts
├── loginInfo.py              # Credential loader (DO NOT modify structure)
├── main.py                   # Entry point
└── requirements.txt
```

## Module Responsibilities

| Module | Responsibility |
|---|---|
| config/config.py | Single source of all constants |
| core/auth_manager.py | Login, TOTP, session, LTP fetch |
| core/websocket_manager.py | Subscribe, reconnect, heartbeat |
| core/tick_processor.py | Normalize ticks, build 1-min and 5-min candles |
| core/market_clock.py | IST time, session gating |
| core/market_regime.py | Classify day as trend/range/volatile/weak |
| core/sector_engine.py | Track sector indices live, align trades by direction |
| core/stock_selector.py | Fetch ScripMaster JSON, cache tokens, build 20-40 stock watchlist daily |
| core/risk_engine.py | Drawdown, position limits, cooldown, sizing |
| core/indicator_engine.py | Per-symbol VWAP, CVD, RVOL, ATR, OR routing |
| core/watchdog.py | Memory monitor, heartbeat, force exit |
| core/platform_engine.py | Orchestrates all subsystems |
| indicators/*.py | Pure stateless/stateful indicator classes |
| strategies/signal_engine.py | Trend, ORB, MeanRev scoring and signal emit |
| execution/paper_engine.py | Fill simulation, slippage, trade lifecycle |
| execution/charges.py | All Indian equity charge calculations |
| analytics/analytics_engine.py | Win rate, profit factor, expectancy, drawdown |
| analytics/report_engine.py | HTML daily report |
| database/db_manager.py | Thread-safe SQLite operations |
| ui/dashboard.py | Flask routes, AJAX API endpoints |
| utils/logger.py | Rotating handlers, per-module loggers |
| utils/helpers.py | IST helpers, memory/CPU probes, normalize_symbol() |

## Event Flow

```
WebSocket Tick
  → platform_engine._on_tick()
    → normalize_symbol()  [strip -EQ / -BE suffixes]
    → if token in SECTOR_INDEX_TOKENS:
        → sector_engine.update(sector, ltp)   [live sector strength]
        → return  [skip candle/indicator pipeline]
    → tick_processor.process_tick()
      → candle updated
      → on candle close → indicator_engine.on_candle()
        → vwap, awvap, atr, opening_range updated
      → signal_engine.evaluate() (5-min candles only)
        → scores signal: vwap/awvap/cvd/rvol/sector/regime
        → if score >= MIN_TRADE_SCORE → paper_engine.execute_signal()
          → risk_engine.can_trade() gate
          → simulate fill + slippage
          → persist to open_positions table
    → on each equity tick → paper_engine.update_position()
      → update unrealized PnL
      → check SL / Target / Trailing Stop
      → if exit → paper_engine.close_position()
        → compute charges → net PnL
        → persist to trades table

Watchdog (independent thread):
  → checks heartbeat every 60s
  → checks memory every 60s
  → checks FORCE_EXIT_TIME every 60s
  → at 15:25 → paper_engine.force_exit_all()

APScheduler:
  → 09:15 → market_open() → build watchlist, subscribe equity + sector index tokens
  → 15:30 → generate daily report
  → every 30min → gc.collect()
```

## Database Schema

| Table | Purpose |
|---|---|
| trades | All closed paper trades |
| open_positions | Live open positions (updated per tick) |
| candles | Completed 1-min and 5-min OHLCV candles |
| logs | DB-level log entries |
| daily_summary | EOD performance summary per date |
| system_health | Live WS/memory/CPU health (single row, id=1) |

## Config Architecture

ALL constants in `config/config.py`. Organized into sections:
- Market Configuration (timings, timezone)
- Trading Configuration (candles, watchlist size)
- Risk Management Configuration (drawdown, sizing, cooldowns)
- Indicator Configuration (periods, thresholds)
- Market Regime Configuration
- Sector Configuration
- Stock Selection Configuration
- Database Configuration (paths, pragmas)
- Logging Configuration (paths, rotation)
- Dashboard Configuration (host, port, refresh)
- WebSocket Configuration (retries, heartbeat)
- SmartAPI Configuration
- System Health Configuration (memory/CPU thresholds)
- Reporting Configuration
- **Instrument Universe Configuration** (`SCRIP_MASTER_URL`, `SCRIP_MASTER_CACHE_FILE`, `SECTOR_INDEX_TOKENS`)
- Charges Configuration

## Naming Conventions

- Classes: PascalCase (`MarketRegimeEngine`)
- Functions/methods: snake_case (`compute_quantity`)
- Constants: UPPER_SNAKE_CASE (`MAX_DAILY_DRAWDOWN_PCT`)
- Files: snake_case (`auth_manager.py`)
- No single-letter variables outside list comprehensions

## Development Rules

1. All constants from `config/config.py` — never hardcode
2. All loggers via `get_logger(__name__)` — never `print()`
3. All DB access via `db_manager` functions — never raw sqlite3 in modules
4. No raw ticks stored — only completed candles
5. No DataFrames in hot path — use deque with fixed maxlen
6. Thread safety: `db_manager` uses a lock; WebSocket on its own thread
7. Watchdog runs independently — forced exit works even if strategy crashes
8. All symbols normalized via `normalize_symbol()` before any dict lookup — prevents `-EQ` suffix mismatches
9. Instrument tokens fetched from ScripMaster at startup — never hardcoded except for the fallback safety-net
