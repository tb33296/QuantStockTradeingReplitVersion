"""
Reporting Engine.
Generates HTML end-of-day reports automatically.
"""

import os
from datetime import date
from typing import Dict

from config.config import REPORT_FOLDER
from analytics.analytics_engine import AnalyticsEngine
from utils.logger import get_logger

logger = get_logger("report_engine")


class ReportEngine:
    """Generates and saves the end-of-day HTML performance report."""

    def __init__(self) -> None:
        self._analytics = AnalyticsEngine()
        os.makedirs(REPORT_FOLDER, exist_ok=True)

    def generate(self, date_str: str = None) -> str:
        """Generate daily report and return the file path."""
        if date_str is None:
            date_str = str(date.today())

        metrics = self._analytics.compute_daily_metrics(date_str)
        self._analytics.save_daily_summary(metrics)

        html = self._build_html(metrics)
        path = os.path.join(REPORT_FOLDER, f"report_{date_str}.html")

        with open(path, "w", encoding="utf-8") as f:
            f.write(html)

        logger.info("Daily report generated: %s", path)
        return path

    def _build_html(self, m: Dict) -> str:
        def row(label: str, value) -> str:
            return f"<tr><td>{label}</td><td>{value}</td></tr>"

        def color(v: float) -> str:
            return "color:#4caf50" if v >= 0 else "color:#f44336"

        strategy_rows = ""
        for strat, data in m.get("by_strategy", {}).items():
            strategy_rows += (
                f"<tr><td>{strat}</td><td>{data['trades']}</td>"
                f"<td style='{color(data['net_pnl'])}'>Rs.{data['net_pnl']:,.2f}</td>"
                f"<td>{data['win_rate']}%</td></tr>"
            )

        sector_rows = ""
        for sector, data in m.get("by_sector", {}).items():
            sector_rows += (
                f"<tr><td>{sector}</td><td>{data['trades']}</td>"
                f"<td style='{color(data['net_pnl'])}'>Rs.{data['net_pnl']:,.2f}</td>"
                f"<td>{data['win_rate']}%</td></tr>"
            )

        net_pnl = m["net_pnl"]
        return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>Trading Report - {m['date']}</title>
<style>
body{{font-family:monospace;background:#111;color:#ccc;padding:20px;margin:0}}
h1,h2{{color:#eee;border-bottom:1px solid #333;padding-bottom:6px}}
table{{border-collapse:collapse;width:100%;margin-bottom:24px}}
th,td{{border:1px solid #333;padding:8px 12px;text-align:left}}
th{{background:#1e1e1e;color:#aaa}}
tr:nth-child(even){{background:#161616}}
.pos{{color:#4caf50}}.neg{{color:#f44336}}
</style>
</head>
<body>
<h1>Daily Trading Report - {m['date']}</h1>

<h2>Summary</h2>
<table>
<tr><th>Metric</th><th>Value</th></tr>
{row('Total Trades', m['total_trades'])}
{row('Winning Trades', m['winning_trades'])}
{row('Losing Trades', m['losing_trades'])}
{row('Win Rate', f"{m['win_rate']}%")}
{row('Gross P&amp;L', f"Rs.{m['gross_pnl']:,.2f}")}
{row('Total Charges', f"Rs.{m['total_charges']:,.2f}")}
{row('Net P&amp;L', f"<span style='{color(net_pnl)}'>Rs.{net_pnl:,.2f}</span>")}
{row('Profit Factor', m['profit_factor'])}
{row('Expectancy', f"Rs.{m['expectancy']:,.2f}")}
{row('Avg Winner', f"Rs.{m['avg_winner']:,.2f}")}
{row('Avg Loser', f"Rs.{m['avg_loser']:,.2f}")}
{row('Max Drawdown', f"Rs.{m['max_drawdown']:,.2f}")}
{row('Best Trade', f"Rs.{m['best_trade']:,.2f}")}
{row('Worst Trade', f"Rs.{m['worst_trade']:,.2f}")}
</table>

<h2>By Strategy</h2>
<table>
<tr><th>Strategy</th><th>Trades</th><th>Net P&amp;L</th><th>Win Rate</th></tr>
{strategy_rows if strategy_rows else '<tr><td colspan="4">No data</td></tr>'}
</table>

<h2>By Sector</h2>
<table>
<tr><th>Sector</th><th>Trades</th><th>Net P&amp;L</th><th>Win Rate</th></tr>
{sector_rows if sector_rows else '<tr><td colspan="4">No data</td></tr>'}
</table>
</body>
</html>"""
