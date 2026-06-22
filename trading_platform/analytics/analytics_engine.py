"""
Analytics Engine.
Computes performance metrics from trade history.
"""

from typing import Dict, List, Optional

from database import db_manager
from utils.helpers import round2, safe_divide
from utils.logger import get_logger

logger = get_logger("analytics_engine")


class AnalyticsEngine:
    """Computes win rate, profit factor, expectancy, drawdown, and more."""

    def compute_daily_metrics(self, date_str: Optional[str] = None) -> Dict:
        """Compute all performance metrics for a given date (today if None)."""
        if date_str is None:
            from utils.helpers import today_ist
            date_str = str(today_ist())

        rows = db_manager.fetchall(
            """
            SELECT net_pnl, gross_pnl, charges, strategy, sector, entry_time, exit_time
            FROM trades
            WHERE status='closed' AND DATE(entry_time)=?
            """,
            (date_str,),
        )

        if not rows:
            return self._empty_metrics(date_str)

        net_pnls = [float(r["net_pnl"]) for r in rows]
        gross_pnls = [float(r["gross_pnl"]) for r in rows]
        charges = [float(r["charges"]) for r in rows]

        winners = [p for p in net_pnls if p > 0]
        losers = [p for p in net_pnls if p <= 0]

        total = len(net_pnls)
        win_count = len(winners)
        loss_count = len(losers)
        win_rate = round2(safe_divide(win_count, total) * 100)

        gross_profit = sum(winners) if winners else 0.0
        gross_loss = abs(sum(losers)) if losers else 0.0
        profit_factor = round2(safe_divide(gross_profit, gross_loss))

        avg_winner = round2(safe_divide(gross_profit, win_count))
        avg_loser = round2(safe_divide(-gross_loss, loss_count))
        expectancy = round2(
            (win_rate / 100 * avg_winner) + ((1 - win_rate / 100) * avg_loser)
        )

        max_drawdown = self._compute_max_drawdown(net_pnls)
        best_trade = round2(max(net_pnls))
        worst_trade = round2(min(net_pnls))

        by_strategy = self._group_by(rows, "strategy")
        by_sector = self._group_by(rows, "sector")
        by_hour = self._group_by_hour(rows)

        return {
            "date": date_str,
            "total_trades": total,
            "winning_trades": win_count,
            "losing_trades": loss_count,
            "win_rate": win_rate,
            "gross_pnl": round2(sum(gross_pnls)),
            "total_charges": round2(sum(charges)),
            "net_pnl": round2(sum(net_pnls)),
            "profit_factor": profit_factor,
            "expectancy": expectancy,
            "avg_winner": avg_winner,
            "avg_loser": avg_loser,
            "max_drawdown": max_drawdown,
            "best_trade": best_trade,
            "worst_trade": worst_trade,
            "by_strategy": by_strategy,
            "by_sector": by_sector,
            "by_hour": by_hour,
        }

    def _compute_max_drawdown(self, pnls: List[float]) -> float:
        peak = 0.0
        max_dd = 0.0
        cumulative = 0.0
        for p in pnls:
            cumulative += p
            if cumulative > peak:
                peak = cumulative
            dd = peak - cumulative
            if dd > max_dd:
                max_dd = dd
        return round2(max_dd)

    def _group_by(self, rows: list, key: str) -> Dict[str, dict]:
        result: Dict[str, dict] = {}
        for r in rows:
            k = r[key] or "unknown"
            if k not in result:
                result[k] = {"trades": 0, "net_pnl": 0.0, "wins": 0}
            result[k]["trades"] += 1
            result[k]["net_pnl"] = round2(result[k]["net_pnl"] + float(r["net_pnl"]))
            if float(r["net_pnl"]) > 0:
                result[k]["wins"] += 1
        for k in result:
            t = result[k]["trades"]
            result[k]["win_rate"] = round2(safe_divide(result[k]["wins"], t) * 100)
        return result

    def _group_by_hour(self, rows: list) -> Dict[str, dict]:
        result: Dict[str, dict] = {}
        for r in rows:
            try:
                hour = str(r["entry_time"])[:13].split(" ")[-1].split(":")[0] + ":00"
            except Exception:
                hour = "unknown"
            if hour not in result:
                result[hour] = {"trades": 0, "net_pnl": 0.0, "wins": 0}
            result[hour]["trades"] += 1
            result[hour]["net_pnl"] = round2(result[hour]["net_pnl"] + float(r["net_pnl"]))
            if float(r["net_pnl"]) > 0:
                result[hour]["wins"] += 1
        return result

    def _empty_metrics(self, date_str: str) -> Dict:
        return {
            "date": date_str,
            "total_trades": 0,
            "winning_trades": 0,
            "losing_trades": 0,
            "win_rate": 0.0,
            "gross_pnl": 0.0,
            "total_charges": 0.0,
            "net_pnl": 0.0,
            "profit_factor": 0.0,
            "expectancy": 0.0,
            "avg_winner": 0.0,
            "avg_loser": 0.0,
            "max_drawdown": 0.0,
            "best_trade": 0.0,
            "worst_trade": 0.0,
            "by_strategy": {},
            "by_sector": {},
            "by_hour": {},
        }

    def save_daily_summary(self, metrics: Dict) -> None:
        """Upsert the daily summary in the database."""
        try:
            db_manager.execute(
                """
                INSERT OR REPLACE INTO daily_summary
                (date, total_trades, winning_trades, losing_trades, gross_pnl,
                 total_charges, net_pnl, max_drawdown, win_rate, profit_factor,
                 best_trade, worst_trade)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    metrics["date"],
                    metrics["total_trades"],
                    metrics["winning_trades"],
                    metrics["losing_trades"],
                    metrics["gross_pnl"],
                    metrics["total_charges"],
                    metrics["net_pnl"],
                    metrics["max_drawdown"],
                    metrics["win_rate"],
                    metrics["profit_factor"],
                    metrics["best_trade"],
                    metrics["worst_trade"],
                ),
            )
        except Exception as exc:
            logger.error("Save daily summary error: %s", exc)
