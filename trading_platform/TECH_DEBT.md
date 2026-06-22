# TECH DEBT

## Known Shortcuts

### 1. Token Map is Hardcoded  [RESOLVED]
- Fix applied: `core/stock_selector.py` now fetches the Angel One ScripMaster JSON
  at startup, parses token IDs for all NIFTY_100_SYMBOLS dynamically, and caches
  the result to `data/scrip_cache.json` (refreshed every 4 hours).  Falls back to
  the stale cache, then to a hardcoded safety net, if the remote fetch fails.
- Symbol normalization (`-EQ` suffix stripping) is applied in `utils/helpers.normalize_symbol`
  and called in `platform_engine._on_tick` before any downstream code sees the symbol.

### 2. Sector Index Tokens Not Yet Subscribed  [RESOLVED]
- Fix applied: `SECTOR_INDEX_TOKENS` added to `config/config.py` (6 known stable NSE index
  tokens: BANKNIFTY, IT, AUTO, PHARMA, FMCG, METAL).
- `platform_engine._on_market_open` now subscribes these tokens alongside the equity watchlist.
- `platform_engine._on_tick` checks each incoming tick's token against a reverse map; if it
  is a sector index tick, the LTP is routed to `sector_engine.update(sector, ltp)` and
  candle/indicator processing is skipped.  Sector strength now updates live.

### 3. ADX Proxy is Simplified
- File: `core/market_regime.py`
- Issue: `_compute_adx_proxy` is a directional movement proxy, not true Wilder ADX.
- Fix: Implement proper Wilder +DI/-DI/ADX using 5-min Nifty candles.
- Priority: MEDIUM.

### 4. Historical RVOL Baseline Not Pre-loaded
- File: `indicators/rvol.py`
- Issue: RVOL starts with no historical baseline on day 1 (defaults to 1.0x).
- Fix: Query candle table for same-period volumes from past N trading days at startup.
- Priority: MEDIUM.

### 5. Market Breadth Engine Not Implemented
- Phase 5 breadth engine is referenced in regime engine but not built as a separate module.
- Fix: Subscribe NIFTY 50 components, count advancers/decliners, feed to regime engine.
- Priority: LOW.

### 6. Screenshot Engine is Stub
- File: `config/config.py` → SCREENSHOT_ENABLED = False
- Issue: No chart screenshot at entry/exit (requires headless browser or matplotlib).
- Fix: Implement matplotlib candle chart save at trade entry/exit.
- Priority: LOW.

### 7. Replay Engine Not Implemented
- Phase 5 replay engine not built in v1.
- Fix: Build a SQLite candle-based replay loop with configurable speed.
- Priority: LOW.

### 8. Live Trading Path Not Enabled
- Paper engine does not send real orders; live execution stub is absent.
- Fix: Add `live_engine.py` mirroring `paper_engine.py` that calls SmartAPI order placement.
- Priority: FUTURE (after extensive paper testing).

### 9. Flask is Single-Threaded for Static Files
- Dashboard uses `threaded=True` but no WSGI server (gunicorn) in production.
- Fix: Use gunicorn for production: `gunicorn -w 1 -b 0.0.0.0:5000 ui.dashboard:app`
- Priority: HIGH for AWS deployment.

### 10. No Authentication on Dashboard
- Flask dashboard has no login protection.
- Fix: Add HTTP Basic Auth or session-based auth before exposing to internet.
- Priority: HIGH for AWS deployment.

## Future Optimizations

- Migrate candle persistence to a background write queue to reduce main loop latency.
- Add per-symbol candle expiry cleanup in SQLite (keep last 5 trading days only).
- Implement trade journal with notes and manual tagging.
- Add Telegram/email alerts for key events (trade entry, SL hit, daily limit reached).
- Build live P&L chart in dashboard using Chart.js with candle history from SQLite.
