---
name: Trading Platform Architecture
description: Key facts about the intraday paper trading platform in trading-platform/
---

# Trading Platform Architecture

## Critical Rules
- ALL constants must come from `config/config.py` — no module may hardcode any value
- Never use `print()` — always `get_logger(__name__)`
- Never store raw ticks — only completed candles (1-min, 5-min) are persisted
- All indicator buffers use `deque(maxlen=N)` — no unbounded lists

## Run Command
`cd trading-platform && python main.py` — starts auth + WebSocket + Flask dashboard on port 5000

## Dependencies That Need Manual Install
- `logzero` — transitive dep of `smartapi-python`, must be installed explicitly
- Full list in `trading-platform/requirements.txt`

## WebSocket Behavior
- Skips connection if watchlist is empty (off-market hours safe)
- During market hours (09:15-15:30 IST), watchlist is built and WS subscribes
- Auto-reconnect with 10 retry limit and 5s delay

## Known Tech Debt
- NIFTY_100_TOKENS hardcoded in stock_selector.py — must fetch live instrument list before live trading
- Sector index WS subscription not wired (sector strength won't update live)
- Historical RVOL baseline not pre-loaded from DB on day 1
- See trading-platform/TECH_DEBT.md for full list

**Why:** Complex multi-phase build (12 phases, 25+ modules); durable facts needed across sessions.
