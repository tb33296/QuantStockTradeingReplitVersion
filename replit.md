# Intraday Paper Trading Platform

A production-grade modular intraday paper trading platform for Indian equity markets using Angel One SmartAPI. Flask dashboard with dark theme, real-time AJAX polling.

## Run & Operate

- `cd trading-platform && python main.py` — start the full platform (auth + WebSocket + Flask dashboard)
- Dashboard: http://localhost:5000
- Required secrets: `API_KEY`, `SECRET_KEY`, `CLIENT_ID`, `PIN`, `TOTP_SECRET`, `APP_PASS`

## Stack

- Python 3.12+, Flask 3.0, APScheduler, SmartAPI Python SDK
- SQLite (WAL mode) via `database/db_manager.py`
- Vanilla JS + CSS (dark theme, no frameworks)
- Indicators: VWAP, Anchored VWAP, CVD, RVOL, ATR, Opening Range

## Where things live

- `trading-platform/config/config.py` — ALL constants (never hardcode elsewhere)
- `trading-platform/core/platform_engine.py` — central orchestrator
- `trading-platform/database/db_manager.py` — SQLite schema and all DB access
- `trading-platform/strategies/signal_engine.py` — all trading strategies
- `trading-platform/execution/paper_engine.py` — paper fill simulation
- `trading-platform/ui/dashboard.py` — Flask routes and API endpoints
- `trading-platform/ui/templates/` — HTML templates (base + 6 pages)
- `trading-platform/ui/static/` — CSS and JS files
- `trading-platform/data/trading.db` — SQLite database (auto-created)
- `trading-platform/logs/` — rotating log files
- `trading-platform/reports/` — HTML daily reports

## Architecture decisions

- ALL constants in `config/config.py` — no module may hardcode any value
- Raw ticks are never stored; only completed 1-min and 5-min candles persist
- All indicator buffers use `deque(maxlen=N)` for fixed memory footprint
- Watchdog runs in an independent thread — forced square-off at 15:25 IST works even if strategy crashes
- Paper engine: realistic slippage simulation + full Indian charge calculation
- WebSocket skips connection if watchlist is empty (off-hours safe)

## Product

- Automated stock selection (20-40 stocks from NIFTY 100/F&O universe)
- Three strategies: Trend Continuation, Opening Range Breakout, Mean Reversion
- Trade quality scoring (min score 3/7 to execute)
- Force square-off at 15:25 IST, end-of-day HTML report at 15:30
- Six-page Flask dashboard: Dashboard, Positions, Trades, Analytics, Logs, Health

## User preferences

- No emojis anywhere
- No heavy frontend frameworks
- Dark theme, table-focused UI
- No Docker, no Redis, no React
- Platform must run in 1 GB RAM

## Gotchas

- SmartAPI WebSocket requires valid tokens to subscribe — empty watchlist skips WS connection cleanly
- `logzero` is a transitive dependency of `smartapi-python` — must be installed separately
- Run `python main.py` from inside `trading-platform/` directory
- Market hours are IST (Asia/Kolkata); Replit runs in UTC — clock comparisons use pytz
- Production deployment: use gunicorn instead of Flask dev server; add auth to dashboard
- See `TECH_DEBT.md` for known gaps (token map hardcoded, breadth engine stub, etc.)

## Pointers

- `MASTER_ARCHITECTURE.md` — full architecture doc, module responsibilities, event flow
- `TECH_DEBT.md` — known gaps and future improvements
- `README.md` — AWS deployment, DuckDNS, HTTPS, and operations guide
