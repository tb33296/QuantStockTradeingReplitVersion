"""
SQLite database manager.
Handles connection lifecycle, schema creation, and thread-safe access.
"""

import sqlite3
import threading
import os
from typing import Any, List, Optional, Tuple

from config.config import SQLITE_DB_PATH, DB_PRAGMA_JOURNAL_MODE, DB_PRAGMA_CACHE_SIZE, DB_PRAGMA_SYNCHRONOUS
from utils.logger import get_logger

logger = get_logger("db_manager")

_lock = threading.Lock()


def _get_connection() -> sqlite3.Connection:
    db_path = os.path.abspath(SQLITE_DB_PATH)
    os.makedirs(os.path.dirname(db_path), exist_ok=True)
    conn = sqlite3.connect(db_path, check_same_thread=False, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute(f"PRAGMA journal_mode={DB_PRAGMA_JOURNAL_MODE}")
    conn.execute(f"PRAGMA cache_size={DB_PRAGMA_CACHE_SIZE}")
    conn.execute(f"PRAGMA synchronous={DB_PRAGMA_SYNCHRONOUS}")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


_conn: Optional[sqlite3.Connection] = None


def get_db() -> sqlite3.Connection:
    global _conn
    if _conn is None:
        _conn = _get_connection()
    return _conn


def execute(sql: str, params: Tuple = ()) -> sqlite3.Cursor:
    with _lock:
        conn = get_db()
        try:
            cursor = conn.execute(sql, params)
            conn.commit()
            return cursor
        except sqlite3.Error as exc:
            logger.error("DB execute error: %s | SQL: %s", exc, sql)
            conn.rollback()
            raise


def execute_many(sql: str, data: List[Tuple]) -> None:
    with _lock:
        conn = get_db()
        try:
            conn.executemany(sql, data)
            conn.commit()
        except sqlite3.Error as exc:
            logger.error("DB executemany error: %s | SQL: %s", exc, sql)
            conn.rollback()
            raise


def fetchall(sql: str, params: Tuple = ()) -> List[sqlite3.Row]:
    with _lock:
        conn = get_db()
        try:
            return conn.execute(sql, params).fetchall()
        except sqlite3.Error as exc:
            logger.error("DB fetchall error: %s | SQL: %s", exc, sql)
            raise


def fetchone(sql: str, params: Tuple = ()) -> Optional[sqlite3.Row]:
    with _lock:
        conn = get_db()
        try:
            return conn.execute(sql, params).fetchone()
        except sqlite3.Error as exc:
            logger.error("DB fetchone error: %s | SQL: %s", exc, sql)
            raise


def init_schema() -> None:
    """Create all tables if they do not exist."""
    statements = [
        """
        CREATE TABLE IF NOT EXISTS trades (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            trade_id        TEXT UNIQUE NOT NULL,
            symbol          TEXT NOT NULL,
            direction       TEXT NOT NULL,
            entry_price     REAL NOT NULL,
            exit_price      REAL,
            quantity        INTEGER NOT NULL,
            entry_time      TEXT NOT NULL,
            exit_time       TEXT,
            stop_loss       REAL NOT NULL,
            target          REAL NOT NULL,
            strategy        TEXT NOT NULL,
            score           INTEGER NOT NULL DEFAULT 0,
            status          TEXT NOT NULL DEFAULT 'open',
            gross_pnl       REAL DEFAULT 0,
            charges         REAL DEFAULT 0,
            net_pnl         REAL DEFAULT 0,
            exit_reason     TEXT,
            sector          TEXT,
            regime          TEXT,
            created_at      TEXT DEFAULT (datetime('now','localtime'))
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS open_positions (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            trade_id        TEXT UNIQUE NOT NULL,
            symbol          TEXT NOT NULL,
            direction       TEXT NOT NULL,
            entry_price     REAL NOT NULL,
            quantity        INTEGER NOT NULL,
            stop_loss       REAL NOT NULL,
            target          REAL NOT NULL,
            trailing_stop   REAL,
            current_price   REAL,
            unrealized_pnl  REAL DEFAULT 0,
            entry_time      TEXT NOT NULL,
            strategy        TEXT NOT NULL,
            score           INTEGER DEFAULT 0,
            updated_at      TEXT DEFAULT (datetime('now','localtime'))
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS candles (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            symbol      TEXT NOT NULL,
            timeframe   INTEGER NOT NULL,
            open        REAL NOT NULL,
            high        REAL NOT NULL,
            low         REAL NOT NULL,
            close       REAL NOT NULL,
            volume      INTEGER NOT NULL,
            timestamp   TEXT NOT NULL,
            UNIQUE(symbol, timeframe, timestamp)
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS logs (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            level       TEXT NOT NULL,
            module      TEXT NOT NULL,
            message     TEXT NOT NULL,
            created_at  TEXT DEFAULT (datetime('now','localtime'))
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS daily_summary (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            date            TEXT UNIQUE NOT NULL,
            total_trades    INTEGER DEFAULT 0,
            winning_trades  INTEGER DEFAULT 0,
            losing_trades   INTEGER DEFAULT 0,
            gross_pnl       REAL DEFAULT 0,
            total_charges   REAL DEFAULT 0,
            net_pnl         REAL DEFAULT 0,
            max_drawdown    REAL DEFAULT 0,
            win_rate        REAL DEFAULT 0,
            profit_factor   REAL DEFAULT 0,
            best_trade      REAL DEFAULT 0,
            worst_trade     REAL DEFAULT 0,
            created_at      TEXT DEFAULT (datetime('now','localtime'))
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS system_health (
            id                  INTEGER PRIMARY KEY AUTOINCREMENT,
            ws_status           TEXT DEFAULT 'disconnected',
            ws_latency_ms       REAL DEFAULT 0,
            reconnect_count     INTEGER DEFAULT 0,
            api_failures        INTEGER DEFAULT 0,
            memory_mb           REAL DEFAULT 0,
            cpu_pct             REAL DEFAULT 0,
            processing_lag_ms   REAL DEFAULT 0,
            updated_at          TEXT DEFAULT (datetime('now','localtime'))
        )
        """,
        "CREATE INDEX IF NOT EXISTS idx_trades_symbol ON trades(symbol)",
        "CREATE INDEX IF NOT EXISTS idx_trades_status ON trades(status)",
        "CREATE INDEX IF NOT EXISTS idx_candles_symbol_tf ON candles(symbol, timeframe)",
        "CREATE INDEX IF NOT EXISTS idx_candles_timestamp ON candles(timestamp)",
    ]

    with _lock:
        conn = get_db()
        for stmt in statements:
            try:
                conn.execute(stmt)
            except sqlite3.Error as exc:
                logger.error("Schema init error: %s", exc)
                raise
        conn.commit()

    logger.info("Database schema initialized at %s", SQLITE_DB_PATH)
