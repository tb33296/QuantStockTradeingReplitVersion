"""
Flask Web Dashboard.
Provides all dashboard routes with AJAX polling.
No heavy frontend frameworks.
"""

import os
from functools import wraps
from typing import Optional

from flask import Flask, render_template, jsonify, request, abort

from config.config import DASHBOARD_HOST, DASHBOARD_PORT, DASHBOARD_DEBUG, DASHBOARD_MAX_LOG_LINES
from database import db_manager
from analytics.analytics_engine import AnalyticsEngine
from utils.helpers import get_memory_mb, get_cpu_pct, today_ist
from utils.logger import get_logger

logger = get_logger("dashboard")

app = Flask(
    __name__,
    template_folder=os.path.join(os.path.dirname(__file__), "templates"),
    static_folder=os.path.join(os.path.dirname(__file__), "static"),
)

_platform_engine = None
_analytics = AnalyticsEngine()


def set_platform_engine(engine) -> None:
    global _platform_engine
    _platform_engine = engine


def _engine_status() -> dict:
    if _platform_engine:
        return _platform_engine.get_status()
    return {
        "ws_status": "disconnected",
        "regime": "unknown",
        "watchlist_size": 0,
        "open_positions": 0,
        "realized_pnl": 0.0,
        "unrealized_pnl": 0.0,
        "trading_halted": False,
        "in_cooldown": False,
        "consecutive_losses": 0,
        "is_entry_allowed": False,
    }


@app.route("/")
def index():
    return render_template("dashboard.html")


@app.route("/positions")
def positions():
    return render_template("positions.html")


@app.route("/trades")
def trades():
    return render_template("trades.html")


@app.route("/analytics")
def analytics_page():
    return render_template("analytics.html")


@app.route("/logs")
def logs_page():
    return render_template("logs.html")


@app.route("/health")
def health_page():
    return render_template("health.html")


# ---- API endpoints ----

@app.route("/api/status")
def api_status():
    status = _engine_status()
    status["memory_mb"] = round(get_memory_mb(), 1)
    status["cpu_pct"] = round(get_cpu_pct(), 1)
    return jsonify(status)


@app.route("/api/positions")
def api_positions():
    rows = db_manager.fetchall(
        """
        SELECT trade_id, symbol, direction, entry_price, quantity,
               stop_loss, target, trailing_stop, current_price,
               unrealized_pnl, entry_time, strategy, score
        FROM open_positions
        ORDER BY entry_time DESC
        """
    )
    return jsonify([dict(r) for r in rows])


@app.route("/api/trades")
def api_trades():
    limit = request.args.get("limit", 100, type=int)
    date_filter = request.args.get("date", str(today_ist()))
    rows = db_manager.fetchall(
        """
        SELECT trade_id, symbol, direction, entry_price, exit_price, quantity,
               entry_time, exit_time, strategy, score, status,
               gross_pnl, charges, net_pnl, exit_reason, sector, regime
        FROM trades
        WHERE DATE(entry_time) = ?
        ORDER BY entry_time DESC
        LIMIT ?
        """,
        (date_filter, limit),
    )
    return jsonify([dict(r) for r in rows])


@app.route("/api/analytics")
def api_analytics():
    date_str = request.args.get("date", str(today_ist()))
    metrics = _analytics.compute_daily_metrics(date_str)
    return jsonify(metrics)


@app.route("/api/logs")
def api_logs():
    from config.config import LOG_FOLDER
    log_file = os.path.join(LOG_FOLDER, "platform.log")
    lines = []
    if os.path.exists(log_file):
        with open(log_file, "r", encoding="utf-8", errors="replace") as f:
            all_lines = f.readlines()
            lines = all_lines[-DASHBOARD_MAX_LOG_LINES:]
    return jsonify({"lines": [l.rstrip() for l in lines]})


@app.route("/api/health")
def api_health():
    row = db_manager.fetchone(
        "SELECT * FROM system_health WHERE id=1"
    )
    if row:
        data = dict(row)
    else:
        data = {
            "ws_status": "disconnected",
            "ws_latency_ms": 0,
            "reconnect_count": 0,
            "api_failures": 0,
            "memory_mb": 0,
            "cpu_pct": 0,
            "updated_at": "N/A",
        }
    data["memory_mb"] = round(get_memory_mb(), 1)
    data["cpu_pct"] = round(get_cpu_pct(), 1)
    return jsonify(data)


@app.route("/api/watchlist")
def api_watchlist():
    if _platform_engine:
        return jsonify({"symbols": _platform_engine._stock_selector.watchlist})
    return jsonify({"symbols": []})


@app.route("/api/sector_strength")
def api_sector_strength():
    if _platform_engine:
        return jsonify(_platform_engine._sector_engine.all_strengths())
    return jsonify({})


@app.route("/api/pnl_summary")
def api_pnl_summary():
    status = _engine_status()
    return jsonify({
        "realized_pnl": status["realized_pnl"],
        "unrealized_pnl": status["unrealized_pnl"],
        "gross_pnl": round(status["realized_pnl"] + status["unrealized_pnl"], 2),
    })


def run_dashboard(platform_engine=None) -> None:
    """Start the Flask dashboard server."""
    if platform_engine:
        set_platform_engine(platform_engine)
    app.run(
        host=DASHBOARD_HOST,
        port=DASHBOARD_PORT,
        debug=DASHBOARD_DEBUG,
        use_reloader=False,
        threaded=True,
    )
