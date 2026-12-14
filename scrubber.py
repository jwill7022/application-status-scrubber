import json, os, time, webbrowser, html, base64
from collections import Counter
from email.utils import parseaddr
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


from email.utils import parsedate_to_datetime

# Later stages override earlier ones when an application has several emails
RANK = {"Applied": 1, "Interviewing": 2, "Rejected": 3, "Offer": 4}

# Map company name variants to one name, e.g. "intuit careers": "intuit"
ALIASES = {}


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
                "last_date": None,
                "emails": 0,
            }
        app = apps[key]
        app["emails"] += 1
        if RANK[r["status"]] > RANK[app["status"]]:
            app["status"] = r["status"]
        try:
            d = parsedate_to_datetime(r["date"])
            if app["last_date"] is None or d > app["last_date"]:
                app["last_date"] = d
        except (TypeError, ValueError):
            pass
    return list(apps.values())


def render(cache):
    apps = group_applications(cache)
    counts = Counter(a["status"] for a in apps)
    data = [counts.get(s, 0) for s in STATUSES]
    apps.sort(key=lambda a: a["last_date"] or 0, reverse=True)
    table = "".join(
        f"<tr><td>{html.escape(a['company'])}</td><td>{html.escape(a['role'])}</td>"
        f"<td>{a['last_date'].strftime('%Y-%m-%d') if a['last_date'] else ''}</td>"
        f"<td>{a['status']}</td><td>{a['emails']}</td></tr>"
        for a in apps
    )
    page = f"""<!doctype html><html><head><meta charset="utf-8">
<meta http-equiv="refresh" content="{REFRESH_SECONDS}">
<title>Job Application Stats</title>
<script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
<style>body{{font-family:system-ui;max-width:900px;margin:2rem auto;padding:0 1rem}}
table{{width:100%;border-collapse:collapse;font-size:14px}}td,th{{border-bottom:1px solid #ddd;padding:6px;text-align:left}}</style>
</head><body>
<h1>Job Applications (last 90 days)</h1>
<p>Applications: {len(apps)} · Updated {time.strftime('%Y-%m-%d %H:%M')}</p>
<canvas id="c" height="120"></canvas>
<table><tr><th>Company</th><th>Role</th><th>Last email</th><th>Status</th><th>Emails</th></tr>{table}</table>
<script>
new Chart(document.getElementById('c'), {{type:'bar',
  data:{{labels:{json.dumps(STATUSES)}, datasets:[{{label:'Applications', data:{json.dumps(data)}}}]}},
  options:{{plugins:{{legend:{{display:false}}}}}}}});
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
