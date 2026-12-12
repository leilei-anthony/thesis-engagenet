"""A browser page that shows a run's progress and can pause, freeze, resume or stop it.

    python scripts/monitor.py --config configs/study.yaml [--port 8765] [--no_browser]

It serves one page on http://127.0.0.1:<port>, visible on this computer only, refreshed
every two seconds. It shows each stage's progress and time left, what each worker is
doing, CPU and memory, the clips excluded so far and why, failures with their last
message, and the end of the log. It shows no image of any participant.

It only reads the run: ``live.json`` (written every second by the run), the ledger
(through a read-only connection) and ``progress.log``. Its buttons write
``control.json``, which the run reads (``src/control.py``). They need a random token
that is printed into the page, so another web page can't press them. The monitor can be
opened and closed at any time without affecting the run.
"""

import argparse
import json
import secrets
import sqlite3
import sys
import threading
import time
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))

import yaml  # noqa: E402

from control import CONTROL_FILE, STATES, read_control, write_control  # noqa: E402
from datasets import resolve_path  # noqa: E402
from live import LIVE_FILE  # noqa: E402
from stages import LEDGER_STAGES, STAGES  # noqa: E402

STALE_SECONDS = 5.0
EXTRACTION_STAGES = ("pass1", "select", "pass2")


def _read_only(path):
    uri = "file:" + urllib.request.pathname2url(str(Path(path).resolve())) + "?mode=ro"
    return sqlite3.connect(uri, uri=True, timeout=5)


def ledger_summary(run_dir):
    """Counts per stage, the outcome of every clip that left the extraction stages, and
    the latest failures, read without writing to the ledger."""
    path = Path(run_dir) / "state.sqlite"
    if not path.exists():
        return None
    db = _read_only(path)
    try:
        counts = {}
        for stage, status, n in db.execute("SELECT stage, status, COUNT(*) FROM units GROUP BY 1, 2"):
            counts.setdefault(stage, {})[status] = n
        meta = dict(db.execute("SELECT name, value FROM meta").fetchall())
        complete = json.loads(meta.get("complete_stages", "[]"))
        stages = []
        for stage in STAGES:
            groups = []
            for name in LEDGER_STAGES[stage]:
                c = counts.get(name, {})
                groups.append({"name": name, "total": sum(c.values()), "done": c.get("done", 0),
                               "failed": c.get("failed", 0), "running": c.get("running", 0)})
            stages.append({"stage": stage, "complete": stage in complete, "groups": groups,
                           "total": sum(g["total"] for g in groups), "done": sum(g["done"] for g in groups),
                           "failed": sum(g["failed"] for g in groups)})
        marks = ",".join("?" * len(EXTRACTION_STAGES))
        outcomes = {}
        for stage, outcome, n in db.execute(
                f"""SELECT stage,
                       CASE WHEN status = 'done' THEN COALESCE(json_extract(info, '$.status'), 'ok')
                            WHEN message = 'timeout' THEN 'timeout'
                            WHEN message LIKE '%HashMismatch%' OR message LIKE '%hash mismatch%'
                                 THEN 'hash_mismatch'
                            ELSE 'error' END,
                       COUNT(*)
                    FROM units WHERE stage IN ({marks}) AND status IN ('done', 'failed')
                    GROUP BY 1, 2""", EXTRACTION_STAGES):
            if outcome != "ok":
                outcomes.setdefault(stage, {})[outcome] = n
        failures = []
        for stage, key, attempts, message, finished in db.execute(
                "SELECT stage, key, attempts, message, finished FROM units WHERE status = 'failed' "
                "ORDER BY finished DESC LIMIT 25"):
            lines = (message or "").strip().splitlines()
            failures.append({"stage": stage, "key": key, "attempts": attempts,
                             "message": lines[-1] if lines else "", "finished": finished})
        return {"stages": stages, "exclusions": outcomes, "failures": failures,
                "failed_total": sum(c.get("failed", 0) for c in counts.values()),
                "sessions": len(json.loads(meta.get("sessions", "[]")))}
    finally:
        db.close()


def log_tail(run_dir, lines=30):
    path = Path(run_dir) / "progress.log"
    if not path.exists():
        return []
    with open(path, "rb") as f:
        f.seek(0, 2)
        f.seek(max(0, f.tell() - 16384))
        text = f.read().decode("utf-8", errors="replace")
    return text.splitlines()[-lines:]


def status_payload(run_dir):
    run_dir = Path(run_dir)
    live = None
    try:
        live = json.loads((run_dir / LIVE_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        pass
    now = time.time()
    running = bool(live) and not live.get("ended") and now - live.get("heartbeat", 0) < STALE_SECONDS
    try:
        ledger = ledger_summary(run_dir)
        ledger_error = None
    except sqlite3.Error as error:
        ledger, ledger_error = None, str(error)
    return {"now": now, "run_dir": str(run_dir), "running": running, "live": live,
            "heartbeat_age": (now - live["heartbeat"]) if live and "heartbeat" in live else None,
            "control": read_control(run_dir), "ledger": ledger, "ledger_error": ledger_error,
            "log": log_tail(run_dir)}


class Handler(BaseHTTPRequestHandler):
    server_version = "monitor"

    def log_message(self, *args):  # quiet
        pass

    def _host_ok(self):
        port = self.server.server_address[1]
        return self.headers.get("Host") in (f"127.0.0.1:{port}", f"localhost:{port}")

    def _send(self, code, body, content_type="application/json"):
        data = body.encode("utf-8") if isinstance(body, str) else body
        self.send_response(code)
        self.send_header("Content-Type", content_type + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):  # noqa: N802
        if not self._host_ok():
            return self._send(403, json.dumps({"error": "forbidden host"}))
        if self.path in ("/", "/index.html"):
            page = PAGE.replace("__TOKEN__", self.server.token).replace("__RUN__", str(self.server.run_dir))
            return self._send(200, page, "text/html")
        if self.path == "/api/status":
            return self._send(200, json.dumps(status_payload(self.server.run_dir), default=str))
        return self._send(404, json.dumps({"error": "not found"}))

    def do_POST(self):  # noqa: N802
        if not self._host_ok() or not secrets.compare_digest(
                self.headers.get("X-Monitor-Token", ""), self.server.token):
            return self._send(403, json.dumps({"error": "forbidden"}))
        if self.path != "/api/control":
            return self._send(404, json.dumps({"error": "not found"}))
        try:
            length = int(self.headers.get("Content-Length", "0"))
            state = json.loads(self.rfile.read(min(length, 4096)) or b"{}").get("state")
        except (ValueError, AttributeError):
            state = None
        if state not in STATES:
            return self._send(400, json.dumps({"error": f"state must be one of {', '.join(STATES)}"}))
        write_control(self.server.run_dir, state, "monitor")
        return self._send(200, json.dumps({"state": state}))


def make_server(run_dir, port=8765, token=None):
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    server.run_dir = Path(run_dir)
    server.token = token or secrets.token_urlsafe(24)
    return server


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--config", help="the run's config, for its run_dir")
    parser.add_argument("--run_dir", help="the run folder, instead of --config")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--no_browser", action="store_true")
    args = parser.parse_args(argv)
    if not args.config and not args.run_dir:
        parser.error("give --config or --run_dir")
    if args.run_dir:
        run_dir = Path(args.run_dir).resolve()
    else:
        config = yaml.safe_load(Path(args.config).read_text(encoding="utf-8"))
        run_dir = resolve_path(config["run_dir"], REPO_ROOT)
    server = make_server(run_dir, args.port)
    url = f"http://127.0.0.1:{server.server_address[1]}/"
    print(f"Monitoring {run_dir}\nOpen {url} (this computer only). Ctrl+C closes the monitor; "
          "the run carries on.")
    if not args.no_browser:
        threading.Timer(0.5, webbrowser.open, args=(url,)).start()
    try:
        server.serve_forever(poll_interval=0.5)
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


PAGE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Run monitor</title>
<style>
.viz-root {
  color-scheme: light;
  --page: #f9f9f9; --surface-1: #ffffff; --text-primary: #191919; --text-secondary: #666666;
  --grid: #e7e7e7; --axis: #c2c2c2; --border: rgba(11,11,11,0.10);
  --fill: #257de0; --track: #cce3fd; --wash: rgba(37,125,224,0.08);
  --good: #0aac23; --warning: #fbb315; --serious: #f18a59; --critical: #dc3c3d; --idle: #9c9c9c;
}
@media (prefers-color-scheme: dark) {
  :root:where(:not([data-theme="light"])) .viz-root {
    color-scheme: dark;
    --page: #0b0b0b; --surface-1: #191919; --text-primary: #efefef; --text-secondary: #9c9c9c;
    --grid: #303030; --axis: #474747; --border: rgba(255,255,255,0.10);
    --fill: #338ced; --track: #1757ac; --wash: rgba(51,140,237,0.12);
  }
}
* { box-sizing: border-box; }
body { margin: 0; }
.viz-root { min-height: 100vh; background: var(--page); color: var(--text-primary);
  font: 14px/1.45 system-ui, -apple-system, "Segoe UI", sans-serif; padding: 20px 24px 40px; }
header { display: flex; flex-wrap: wrap; align-items: center; gap: 12px 20px; margin-bottom: 16px; }
h1 { font-size: 18px; font-weight: 600; margin: 0; }
.sub { color: var(--text-secondary); font-size: 12px; }
.badge { display: inline-flex; align-items: center; gap: 6px; padding: 3px 10px; border-radius: 999px;
  border: 1px solid var(--border); background: var(--surface-1); font-weight: 600; }
.dot { width: 10px; height: 10px; border-radius: 50%; display: inline-block; }
.buttons { display: flex; gap: 8px; margin-left: auto; flex-wrap: wrap; }
button { font: inherit; padding: 6px 14px; border-radius: 6px; border: 1px solid var(--border);
  background: var(--surface-1); color: var(--text-primary); cursor: pointer; }
button:hover { background: var(--wash); }
button:disabled { opacity: 0.45; cursor: default; }
button.danger { border-color: var(--critical); }
.grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(340px, 1fr)); gap: 16px; }
.card { background: var(--surface-1); border: 1px solid var(--border); border-radius: 10px; padding: 14px 16px; }
.card h2 { font-size: 13px; font-weight: 600; margin: 0 0 10px; color: var(--text-secondary); }
.tiles { display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 12px; margin-bottom: 16px; }
.tile { background: var(--surface-1); border: 1px solid var(--border); border-radius: 10px; padding: 12px 14px; }
.tile .label { color: var(--text-secondary); font-size: 12px; }
.tile .value { font-size: 22px; font-weight: 600; margin-top: 2px; }
.tile .note { color: var(--text-secondary); font-size: 12px; }
.meter-row { display: grid; grid-template-columns: 110px 1fr 150px; align-items: center; gap: 10px; padding: 5px 0; }
.meter-row .name { font-weight: 500; }
.meter-row .fig { text-align: right; font-variant-numeric: tabular-nums; color: var(--text-secondary); font-size: 12px; }
.track { height: 8px; border-radius: 999px; background: var(--track); overflow: hidden; }
.track > span { display: block; height: 100%; border-radius: 999px; background: var(--fill); }
.track.small { height: 4px; }
.current .name::after { content: "  \25B6"; font-size: 10px; color: var(--text-secondary); }
table { width: 100%; border-collapse: collapse; font-size: 12px; }
th { text-align: left; color: var(--text-secondary); font-weight: 500; border-bottom: 1px solid var(--axis); padding: 4px 6px; }
td { border-bottom: 1px solid var(--grid); padding: 5px 6px; vertical-align: top; }
td.num { text-align: right; font-variant-numeric: tabular-nums; }
.bars .row { display: grid; grid-template-columns: 150px 1fr 60px; gap: 8px; align-items: center; padding: 3px 0; }
.bars .bar { height: 14px; background: var(--fill); border-radius: 0 4px 4px 0; min-width: 2px; }
.bars .fig { font-variant-numeric: tabular-nums; font-size: 12px; }
.muted { color: var(--text-secondary); }
pre { margin: 0; font: 12px/1.5 ui-monospace, Consolas, monospace; white-space: pre-wrap; word-break: break-word;
  max-height: 320px; overflow: auto; }
.empty { color: var(--text-secondary); font-size: 12px; }
.wide { grid-column: 1 / -1; }
</style>
</head>
<body>
<div class="viz-root">
  <header>
    <div>
      <h1>Run monitor</h1>
      <div class="sub" id="rundir">__RUN__</div>
    </div>
    <span class="badge" id="state" role="status"><span class="dot"></span><span>loading</span></span>
    <span class="sub" id="beat"></span>
    <div class="buttons">
      <button id="b-pause" title="No new unit starts. Running units finish, and the workers stay loaded.">Pause</button>
      <button id="b-freeze" title="Also suspends the workers at once. Their time doesn't count toward timeouts.">Pause now</button>
      <button id="b-run" title="Carry on.">Resume</button>
      <button id="b-stop" class="danger" title="Like one Ctrl+C: running units finish, then the run exits. Run the same command again to continue.">Stop</button>
    </div>
  </header>

  <div class="tiles" id="tiles"></div>

  <div class="grid">
    <section class="card"><h2>Stages</h2><div id="stages"></div></section>
    <section class="card"><h2>Workers</h2><div id="workers"></div></section>
    <section class="card"><h2>Clips excluded so far</h2><div id="excl"></div></section>
    <section class="card"><h2>Failures (latest first)</h2><div id="fail"></div></section>
    <section class="card wide"><h2>Log</h2><pre id="log"></pre></section>
  </div>
</div>
<script>
const TOKEN = "__TOKEN__";
const STATUS = {
  running: ["var(--good)", "▶", "Running"], pausing: ["var(--warning)", "⏸", "Pausing (units finishing)"],
  paused: ["var(--warning)", "⏸", "Paused"], frozen: ["var(--serious)", "❄", "Paused now (workers suspended)"],
  stopping: ["var(--critical)", "■", "Stopping"], idle: ["var(--idle)", "○", "Not running"],
};
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;","\"":"&quot;","'":"&#39;"}[c]));
const num = n => (n ?? 0).toLocaleString("en-US");
function dur(s) {
  if (s == null || !isFinite(s)) return "–";
  s = Math.round(s);
  if (s < 60) return s + " s";
  const m = Math.round(s / 60);
  if (m < 60) return m + " min";
  const h = Math.floor(m / 60), r = m % 60;
  if (h < 48) return h + " h " + r + " min";
  return Math.floor(h / 24) + " d " + (h % 24) + " h";
}
function meter(done, total, small) {
  const pct = total ? Math.min(100, 100 * done / total) : 0;
  return `<div class="track${small ? " small" : ""}" role="progressbar" aria-valuemin="0" aria-valuemax="${total}" aria-valuenow="${done}"><span style="width:${pct.toFixed(2)}%"></span></div>`;
}
async function control(state) {
  if (state === "stop" && !confirm("Stop the run after the running units finish? Run the same command again to continue.")) return;
  const r = await fetch("/api/control", {method: "POST", headers: {"Content-Type": "application/json", "X-Monitor-Token": TOKEN},
                                         body: JSON.stringify({state})});
  if (!r.ok) alert("The run did not accept the command: " + r.status);
  refresh();
}
document.getElementById("b-pause").onclick = () => control("pause");
document.getElementById("b-freeze").onclick = () => control("freeze");
document.getElementById("b-run").onclick = () => control("run");
document.getElementById("b-stop").onclick = () => control("stop");

function render(d) {
  const live = d.live || {};
  const state = d.running ? (live.state || "running") : "idle";
  const [color, icon, label] = STATUS[state] || STATUS.running;
  const requested = d.control !== "run" && d.running ? ` (asked: ${d.control === "freeze" ? "pause now" : d.control})` : "";
  document.getElementById("state").innerHTML = `<span class="dot" style="background:${color}"></span><span>${icon} ${esc(label)}${esc(requested)}</span>`;
  document.getElementById("beat").textContent = d.heartbeat_age == null ? "no live status yet"
    : d.running ? `updated ${d.heartbeat_age.toFixed(0)} s ago` : `last seen ${dur(d.heartbeat_age)} ago` + (live.ended ? ` (${live.state})` : "");
  for (const [id, s] of [["b-pause", "pause"], ["b-freeze", "freeze"], ["b-run", "run"], ["b-stop", "stop"]])
    document.getElementById(id).disabled = !d.running || d.control === s;

  const res = live.resources || {};
  const tiles = [
    ["Stage", live.stage ? `${live.stage_index}/${live.n_stages} ${live.stage}` : "–", live.label || ""],
    ["Done", live.total ? `${num(live.done)} / ${num(live.total)}` : "–", live.unit || ""],
    ["Time left in stage", d.running ? dur(live.seconds_left) : "–", live.rate_per_hour ? `${live.rate_per_hour.toFixed(1)} ${live.unit || "units"} per hour` : "rate after the first units"],
    ["Failed in stage", live.stage ? num(live.failed) : "–", d.ledger ? `${num(d.ledger.failed_total)} in the whole run` : ""],
    ["CPU", res.cpu_percent != null ? res.cpu_percent.toFixed(0) + "%" : "–", res.cpu_count ? res.cpu_count + " logical cores" : ""],
    ["Memory in use", res.memory_used_percent != null ? res.memory_used_percent.toFixed(0) + "%" : "–",
      res.run_rss_mb != null ? `run: ${(res.run_rss_mb / 1024).toFixed(1)} GB, free: ${(res.memory_available_mb / 1024).toFixed(1)} GB` : ""],
  ];
  document.getElementById("tiles").innerHTML = tiles.map(([l, v, n]) =>
    `<div class="tile"><div class="label">${esc(l)}</div><div class="value">${esc(v)}</div><div class="note">${esc(n)}</div></div>`).join("");

  const L = d.ledger;
  document.getElementById("stages").innerHTML = !L ? `<div class="empty">${esc(d.ledger_error || "The run has not started.")}</div>` :
    L.stages.map(s => {
      const cur = d.running && live.stage && live.stage.split(".")[0] === s.stage;
      const fig = s.total ? `${num(s.done)} / ${num(s.total)}${s.failed ? `, ${num(s.failed)} failed` : ""}` : "not started";
      const title = s.groups.map(g => `${g.name}: ${g.done}/${g.total} done, ${g.failed} failed`).join("\n");
      return `<div class="meter-row${cur ? " current" : ""}" title="${esc(title)}"><span class="name">${esc(s.stage)}</span>${meter(s.done, s.total)}<span class="fig">${s.complete ? "complete" : esc(fig)}</span></div>`;
    }).join("");

  const workers = Object.entries(live.workers || {});
  const procs = (res.processes) || {};
  document.getElementById("workers").innerHTML = !d.running || !workers.length ? `<div class="empty">No workers running.</div>` :
    `<table><thead><tr><th>#</th><th>Unit</th><th>Running</th><th>Inside the unit</th><th class="num">CPU</th><th class="num">Memory</th></tr></thead><tbody>` +
    workers.map(([slot, w]) => {
      const p = procs["worker " + slot] || (w.pid === live.pid ? procs.main : null) || {};
      const inner = w.inner ? `${esc(w.inner.label)} ${w.inner.i}/${w.inner.total}${meter(w.inner.i, w.inner.total, true)}` : "";
      return `<tr><td>${esc(slot)}</td><td>${w.unit ? esc(w.unit) : '<span class="muted">idle</span>'}</td><td>${w.unit ? dur(w.running_seconds) : ""}</td>` +
        `<td>${inner}</td><td class="num">${p.cpu_percent != null ? p.cpu_percent.toFixed(0) + "%" : ""}</td><td class="num">${p.rss_mb != null ? (p.rss_mb / 1024).toFixed(2) + " GB" : ""}</td></tr>`;
    }).join("") + "</tbody></table>";

  const ex = [];
  for (const [stage, reasons] of Object.entries((L && L.exclusions) || {}))
    for (const [reason, n] of Object.entries(reasons)) ex.push([`${stage}: ${reason.replaceAll("_", " ")}`, n]);
  ex.sort((a, b) => b[1] - a[1]);
  const maxEx = Math.max(1, ...ex.map(e => e[1]));
  document.getElementById("excl").innerHTML = !ex.length ? `<div class="empty">None so far.</div>` :
    `<div class="bars">` + ex.map(([k, n]) =>
      `<div class="row" title="${esc(k)}: ${num(n)} clips"><span>${esc(k)}</span><div><div class="bar" style="width:${(100 * n / maxEx).toFixed(1)}%"></div></div><span class="fig">${num(n)}</span></div>`).join("") + `</div>`;

  const fails = (L && L.failures) || [];
  document.getElementById("fail").innerHTML = !fails.length ? `<div class="empty">None.</div>` :
    `<table><thead><tr><th>Stage</th><th>Unit</th><th class="num">Tries</th><th>Last message</th></tr></thead><tbody>` +
    fails.map(f => `<tr><td>${esc(f.stage)}</td><td>${esc(f.key)}</td><td class="num">${f.attempts}</td><td>${esc(f.message)}</td></tr>`).join("") + "</tbody></table>";

  const log = document.getElementById("log");
  const atEnd = log.scrollTop + log.clientHeight >= log.scrollHeight - 4;
  log.textContent = (d.log || []).join("\n");
  if (atEnd) log.scrollTop = log.scrollHeight;
}
async function refresh() {
  try {
    const r = await fetch("/api/status", {cache: "no-store"});
    render(await r.json());
  } catch (e) {
    document.getElementById("state").innerHTML = `<span class="dot" style="background:var(--idle)"></span><span>Monitor not reachable</span>`;
  }
}
refresh();
setInterval(refresh, 2000);
</script>
</body>
</html>
"""


if __name__ == "__main__":
    sys.exit(main())
