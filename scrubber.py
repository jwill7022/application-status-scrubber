import json, os, time, webbrowser, html, base64
from collections import Counter
from email.utils import parseaddr, parsedate_to_datetime
import anthropic
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

SCOPES = ["https://www.googleapis.com/auth/gmail.readonly"]
QUERY = (
    "newer_than:90d (application OR applied OR interview OR offer OR rejection OR "
    '"thank you for applying" OR position OR role OR candidate)'
)
REFRESH_SECONDS = 300
OUT = "applications.html"
CACHE = "classified.json"
MODEL = "claude-haiku-5-5"
STATUSES = ["Applied", "Interviewing", "Offer", "Rejected"]

# Later stages override earlier ones when an application has several emails
RANK = {"Applied": 1, "Interviewing": 2, "Rejected": 3, "Offer": 4}

# Map company name variants to one name, e.g. "intuit careers": "intuit"
ALIASES = {}

# Sankey node and flow colors, keyed by the stage name
STATUS_COLORS = {
    "Applied": "#8a8f98",
    "No response yet": "#e6b800",
    "Interviewing": "#4a90d9",
    "Offer": "#2e9e5b",
    "Rejected": "#d64545",
}

client = anthropic.Anthropic()  # reads ANTHROPIC_API_KEY

PROMPT = """You classify emails for a job seeker's application tracker.
Reply with JSON only, no other text, in this format:
{{"company": "...", "role": "...", "status": "Applied|Interviewing|Offer|Rejected|Not job-related"}}

Use "Rejected" only if the email clearly says the applicant was not selected or is not moving forward.
Use "Not job-related" for newsletters, job alerts, marketing, and anything that is not about the applicant's own application.

From: {sender}
Subject: {subject}
Body:
{body}"""


def get_service():
    creds = None
    if os.path.exists("token.json"):
        creds = Credentials.from_authorized_user_file("token.json", SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file("credentials.json", SCOPES)
            creds = flow.run_local_server(port=0)
        with open("token.json", "w") as f:
            f.write(creds.to_json())
    return build("gmail", "v1", credentials=creds)


def decode(data):
    data += "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(data).decode("utf-8", errors="ignore")


def get_body(payload):
    """Walk the MIME tree and return the first plain-text part."""
    if payload.get("mimeType") == "text/plain" and payload.get("body", {}).get("data"):
        return decode(payload["body"]["data"])
    for part in payload.get("parts", []) or []:
        text = get_body(part)
        if text:
            return text
    return ""


def classify_with_claude(sender, subject, body):
    prompt = PROMPT.format(sender=sender, subject=subject, body=body[:4000])
    resp = client.messages.create(
        model=MODEL, max_tokens=1000, messages=[{"role": "user", "content": prompt}]
    )
    text = "".join(block.text for block in resp.content if block.type == "text")
    try:
        return json.loads(text.strip())
    except json.JSONDecodeError:
        return {"company": sender, "role": "", "status": "Not job-related"}


def load_cache():
    if os.path.exists(CACHE):
        with open(CACHE) as f:
            return json.load(f)
    return {}


def save_cache(cache):
    with open(CACHE, "w") as f:
        json.dump(cache, f, indent=2)


def sync(service, cache):
    ids = (
        service.users()
        .messages()
        .list(userId="me", q=QUERY, maxResults=500)
        .execute()
        .get("messages", [])
    )
    new = [m["id"] for m in ids if m["id"] not in cache]
    print(f"{len(ids)} matching emails, {len(new)} new to classify.")
    for mid in new:
        msg = (
            service.users().messages().get(userId="me", id=mid, format="full").execute()
        )
        h = {x["name"]: x["value"] for x in msg["payload"]["headers"]}
        sender_name, sender_addr = parseaddr(h.get("From", ""))
        subject = h.get("Subject", "")
        body = get_body(msg["payload"]) or msg.get("snippet", "")
        result = classify_with_claude(h.get("From", ""), subject, body)
        cache[mid] = {
            "company": result.get("company") or sender_name or sender_addr,
            "role": result.get("role", ""),
            "subject": subject,
            "date": h.get("Date", ""),
            "status": result.get("status", "Not job-related"),
        }
        save_cache(cache)  # save after each email so progress survives a crash
        render(cache)  # redraw the page so the chart updates as you go
    return cache


def norm(s):
    s = (s or "").lower().strip()
    return ALIASES.get(s, s)


def group_applications(cache):
    apps = {}
    for r in cache.values():
        if r["status"] not in RANK:
            continue
        key = (norm(r["company"]), norm(r.get("role", "")))
        if key not in apps:
            apps[key] = {
                "company": r["company"],
                "role": r.get("role", ""),
                "status": r["status"],
                "seen": set(),
                "last_date": None,
                "emails": 0,
            }
        app = apps[key]
        app["emails"] += 1
        app["seen"].add(r["status"])
        if RANK[r["status"]] > RANK[app["status"]]:
            app["status"] = r["status"]
        try:
            d = parsedate_to_datetime(r["date"])
            if app["last_date"] is None or d > app["last_date"]:
                app["last_date"] = d
        except (TypeError, ValueError):
            pass
    return list(apps.values())


def build_flows(apps):
    counts = Counter()
    for a in apps:
        seen = a["seen"]
        if "Offer" in seen:
            if "Interviewing" in seen:
                counts[("Applied", "Interviewing")] += 1
                counts[("Interviewing", "Offer")] += 1
            else:
                counts[("Applied", "Offer")] += 1
        elif "Rejected" in seen:
            if "Interviewing" in seen:
                counts[("Applied", "Interviewing")] += 1
                counts[("Interviewing", "Rejected")] += 1
            else:
                counts[("Applied", "Rejected")] += 1
        elif "Interviewing" in seen:
            counts[("Applied", "Interviewing")] += 1
        else:
            counts[("Applied", "No response yet")] += 1
    return [{"from": f, "to": t, "flow": n} for (f, t), n in counts.items()]


def render(cache):
    apps = group_applications(cache)
    flows = build_flows(apps)
    apps.sort(key=lambda a: a["last_date"] or 0, reverse=True)
    table = "".join(
        f"<tr><td>{html.escape(a['company'])}</td><td>{html.escape(a['role'])}</td>"
        f"<td>{a['last_date'].strftime('%Y-%m-%d') if a['last_date'] else ''}</td>"
        f"<td>{a['status']}</td><td>{a['emails']}</td></tr>"
        for a in apps
    )
    colors_json = json.dumps(STATUS_COLORS)
    page = f"""<!doctype html><html><head><meta charset="utf-8">
<meta http-equiv="refresh" content="{REFRESH_SECONDS}">
<title>Job Application Stats</title>
<script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.1/dist/chart.umd.min.js"></script>
<script src="https://cdn.jsdelivr.net/npm/chartjs-chart-sankey@0.25.1/dist/chartjs-chart-sankey.min.js"></script>
<style>body{{font-family:system-ui;max-width:900px;margin:2rem auto;padding:0 1rem}}
table{{width:100%;border-collapse:collapse;font-size:14px}}td,th{{border-bottom:1px solid #ddd;padding:6px;text-align:left}}</style>
</head><body>
<h1>Job Applications (last 90 days)</h1>
<p>Applications: {len(apps)} · Updated {time.strftime('%Y-%m-%d %H:%M')}</p>
<canvas id="c" height="160"></canvas>
<table><tr><th>Company</th><th>Role</th><th>Last email</th><th>Status</th><th>Emails</th></tr>{table}</table>
<script>
const STATUS_COLORS = {colors_json};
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
    with open(OUT, "w", encoding="utf-8") as f:
        f.write(page)


if __name__ == "__main__":
    service = get_service()
    webbrowser.open("file://" + os.path.abspath(OUT))
    while True:
        cache = sync(service, load_cache())
        render(cache)
        print(f"Page updated. Next check in {REFRESH_SECONDS // 60} min.")
        time.sleep(REFRESH_SECONDS)
