// Analytics page

function todayStr() {
  return new Date().toLocaleDateString("en-CA", { timeZone: "Asia/Kolkata" });
}

function getDate() {
  const el = document.getElementById("analytics-date");
  return el ? el.value || todayStr() : todayStr();
}

function buildGroupTable(tableId, data) {
  const tbody = document.querySelector(`#${tableId} tbody`);
  const entries = Object.entries(data || {});
  if (!entries.length) { tbody.innerHTML = emptyRow(4); return; }
  tbody.innerHTML = entries.map(([k, v]) => {
    const net = parseFloat(v.net_pnl) || 0;
    return `<tr>
      <td>${k}</td>
      <td>${v.trades || 0}</td>
      <td class="${pnlClass(net)}">${fmtPnl(net)}</td>
      <td>${v.win_rate || 0}%</td>
    </tr>`;
  }).join("");
}

async function fetchAnalytics() {
  const date = getDate();
  try {
    const r = await fetch(`/api/analytics?date=${date}`);
    const d = await r.json();

    setElText("a-win-rate", (d.win_rate || 0) + "%");
    setElText("a-profit-factor", d.profit_factor || 0);
    setElText("a-total", d.total_trades || 0);
    setElText("a-max-dd", fmtPnl(-(d.max_drawdown || 0)));

    const expEl = document.getElementById("a-expectancy");
    if (expEl) { expEl.textContent = fmtPnl(d.expectancy); expEl.className = "card-value pnl " + pnlClass(d.expectancy); }

    const netEl = document.getElementById("a-net-pnl");
    if (netEl) { netEl.textContent = fmtPnl(d.net_pnl); netEl.className = "card-value pnl " + pnlClass(d.net_pnl); }

    const winEl = document.getElementById("a-avg-win");
    if (winEl) { winEl.textContent = fmtPnl(d.avg_winner); }

    const loseEl = document.getElementById("a-avg-lose");
    if (loseEl) { loseEl.textContent = fmtPnl(-(d.avg_loser || 0)); }

    buildGroupTable("strategy-table", d.by_strategy);
    buildGroupTable("sector-perf-table", d.by_sector);

    const hourTbody = document.querySelector("#hour-table tbody");
    const hours = Object.entries(d.by_hour || {});
    if (!hours.length) { hourTbody.innerHTML = emptyRow(4); return; }
    hours.sort((a, b) => a[0].localeCompare(b[0]));
    hourTbody.innerHTML = hours.map(([h, v]) => {
      const net = parseFloat(v.net_pnl) || 0;
      return `<tr><td>${h}</td><td>${v.trades}</td><td class="${pnlClass(net)}">${fmtPnl(net)}</td><td>${v.wins}</td></tr>`;
    }).join("");
  } catch (e) {}
}

document.addEventListener("DOMContentLoaded", () => {
  const dateEl = document.getElementById("analytics-date");
  if (dateEl) { dateEl.value = todayStr(); dateEl.addEventListener("change", fetchAnalytics); }
  fetchAnalytics();
  setInterval(fetchAnalytics, 10000);
});
