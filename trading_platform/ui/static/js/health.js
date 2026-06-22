// Health page

async function fetchHealth() {
  try {
    const r = await fetch("/api/health");
    const d = await r.json();
    setElText("h-ws-status", d.ws_status || "--");
    setElText("h-ws-latency", fmtNum(d.ws_latency_ms || 0, 1) + " ms");
    setElText("h-reconnects", d.reconnect_count || 0);
    setElText("h-memory", fmtNum(d.memory_mb || 0, 1) + " MB");
    setElText("h-cpu", fmtNum(d.cpu_pct || 0, 1) + "%");
    setElText("h-api-fail", d.api_failures || 0);
    setElText("hd-ws-status", d.ws_status || "--");
    setElText("hd-ws-latency", fmtNum(d.ws_latency_ms || 0, 1) + " ms");
    setElText("hd-reconnects", d.reconnect_count || 0);
    setElText("hd-api-failures", d.api_failures || 0);
    setElText("hd-memory", fmtNum(d.memory_mb || 0, 1) + " MB");
    setElText("hd-cpu", fmtNum(d.cpu_pct || 0, 1) + "%");
    setElText("hd-updated", d.updated_at || "--");
  } catch (e) {}
}

document.addEventListener("DOMContentLoaded", () => {
  fetchHealth();
  setInterval(fetchHealth, 5000);
});
