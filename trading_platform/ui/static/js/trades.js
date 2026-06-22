// Trades page

function todayStr() {
  return new Date().toLocaleDateString("en-CA", { timeZone: "Asia/Kolkata" });
}

function getDate() {
  const el = document.getElementById("trade-date");
  return el ? el.value || todayStr() : todayStr();
}

async function fetchTrades() {
  const date = getDate();
  try {
    const r = await fetch(`/api/trades?date=${date}&limit=200`);
    const rows = await r.json();
    const tbody = document.querySelector("#trades-table tbody");

    if (!rows.length) {
      tbody.innerHTML = emptyRow(13);
      setElText("t-total", 0);
      setElText("t-net-pnl", "Rs.0.00");
      setElText("t-win-rate", "0%");
      return;
    }

    const total = rows.length;
    const wins = rows.filter(r => parseFloat(r.net_pnl) > 0).length;
    const netPnl = rows.reduce((s, r) => s + parseFloat(r.net_pnl || 0), 0);
    setElText("t-total", total);
    const npEl = document.getElementById("t-net-pnl");
    if (npEl) { npEl.textContent = fmtPnl(netPnl); npEl.className = "card-value pnl " + pnlClass(netPnl); }
    setElText("t-win-rate", ((wins / total) * 100).toFixed(1) + "%");

    tbody.innerHTML = rows.map(t => {
      const net = parseFloat(t.net_pnl) || 0;
      return `<tr>
        <td>${t.symbol}</td>
        <td>${t.direction}</td>
        <td>${t.quantity}</td>
        <td>${fmtNum(t.entry_price)}</td>
        <td>${t.exit_price ? fmtNum(t.exit_price) : "--"}</td>
        <td class="${pnlClass(t.gross_pnl)}">${fmtPnl(t.gross_pnl)}</td>
        <td>${fmtPnl(-(t.charges || 0))}</td>
        <td class="${pnlClass(net)}">${fmtPnl(net)}</td>
        <td>${t.strategy || "--"}</td>
        <td>${t.score || 0}</td>
        <td>${t.exit_reason || "--"}</td>
        <td>${t.entry_time || "--"}</td>
        <td>${t.exit_time || "--"}</td>
      </tr>`;
    }).join("");
  } catch (e) {}
}

document.addEventListener("DOMContentLoaded", () => {
  const dateEl = document.getElementById("trade-date");
  if (dateEl) { dateEl.value = todayStr(); dateEl.addEventListener("change", fetchTrades); }
  fetchTrades();
  setInterval(fetchTrades, 5000);
});
