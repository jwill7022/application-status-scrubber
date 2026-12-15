import html
import json
import time
from datetime import datetime, timezone

from .analytics import build_flows, group_applications
from .config import OUT, REFRESH_SECONDS, STATUS_COLORS

_EARLIEST = datetime.min.replace(tzinfo=timezone.utc)


def build_page(cache, updated=None):
    apps = group_applications(cache)
    flows = build_flows(apps)
    apps.sort(key=lambda a: a["last_date"] or _EARLIEST, reverse=True)
    rows = "".join(
        f"<tr><td>{html.escape(a['company'])}</td><td>{html.escape(a['role'])}</td>"
        f"<td>{a['last_date'].strftime('%Y-%m-%d') if a['last_date'] else ''}</td>"
        f"<td>{a['status']}</td><td>{a['emails']}</td></tr>"
        for a in apps
    )
    updated = updated or time.strftime("%Y-%m-%d %H:%M")
    return f"""<!doctype html><html><head><meta charset="utf-8">
<meta http-equiv="refresh" content="{REFRESH_SECONDS}">
<title>Job Application Stats</title>
<script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.1/dist/chart.umd.min.js"></script>
<script src="https://cdn.jsdelivr.net/npm/chartjs-chart-sankey@0.25.1/dist/chartjs-chart-sankey.min.js"></script>
<style>body{{font-family:system-ui;max-width:900px;margin:2rem auto;padding:0 1rem}}
table{{width:100%;border-collapse:collapse;font-size:14px}}td,th{{border-bottom:1px solid #ddd;padding:6px;text-align:left}}</style>
</head><body>
<h1>Job Applications (last 90 days)</h1>
<p>Applications: {len(apps)} · Updated {updated}</p>
<canvas id="c" height="160"></canvas>
<table><tr><th>Company</th><th>Role</th><th>Last email</th><th>Status</th><th>Emails</th></tr>{rows}</table>
<script>
const STATUS_COLORS = {json.dumps(STATUS_COLORS)};
const colorOf = name => STATUS_COLORS[name] || "#999999";
const endName = (ctx, side) => {{
  const r = ctx.raw || {{}};
  const v = r[side] !== undefined ? r[side] : (r._custom && r._custom[side]);
  return typeof v === "string" ? v : ((v && v.key) || "");
}};
new Chart(document.getElementById("c"), {{
  type: "sankey",
  data: {{ datasets: [{{
    data: {json.dumps(flows)},
    colorMode: "from",
    colorFrom: ctx => colorOf(endName(ctx, "from")),
    colorTo: ctx => colorOf(endName(ctx, "to")),
    size: "max"
  }}] }},
  options: {{ plugins: {{ legend: {{ display: false }} }} }}
}});
</script></body></html>"""


def write_page(cache, path=OUT):
    with open(path, "w", encoding="utf-8") as f:
        f.write(build_page(cache))
