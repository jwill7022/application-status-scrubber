import json, os, time, webbrowser, html
from collections import Counter
from email.utils import parseaddr
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

SCOPES = ["https://www.googleapis.com/auth/gmail.readonly"]
QUERY = ('newer_than:90d (application OR applied OR interview OR "job offer" OR '
         'unfortunately OR "not moving forward" OR "thank you for applying")')
REFRESH_SECONDS = 300
OUT = "applications.html"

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

def classify(text):
    t = text.lower()
    if any(k in t for k in ["unfortunately", "not moving forward", "regret to inform", "not selected"]):
        return "Rejected"
    if any(k in t for k in ["job offer", "offer letter", "pleased to offer", "extend an offer"]):
        return "Offer"
    if any(k in t for k in ["interview", "schedule a call", "next steps"]):
        return "Interviewing"
    return "Applied"

def fetch_applications(service):
    ids = service.users().messages().list(userId="me", q=QUERY, maxResults=500).execute().get("messages", [])
    rows = []
    for m in ids:
        msg = service.users().messages().get(userId="me", id=m["id"], format="metadata",
                metadataHeaders=["From", "Subject", "Date"]).execute()
        h = {x["name"]: x["value"] for x in msg["payload"]["headers"]}
        name, addr = parseaddr(h.get("From", ""))
        subject = h.get("Subject", "")
        rows.append({
            "company": name or addr.split("@")[-1],
            "subject": subject,
            "date": h.get("Date", ""),
            "status": classify(f'{subject} {msg.get("snippet", "")}'),
        })
    return rows

def render(rows):
    labels = ["Applied", "Interviewing", "Offer", "Rejected"]
    counts = Counter(r["status"] for r in rows)
    data = [counts.get(l, 0) for l in labels]
    table = "".join(
        f"<tr><td>{html.escape(r['company'])}</td><td>{html.escape(r['subject'])}</td>"
        f"<td>{html.escape(r['date'])}</td><td>{r['status']}</td></tr>"
        for r in rows)
    page = f"""<!doctype html><html><head><meta charset="utf-8">
<meta http-equiv="refresh" content="{REFRESH_SECONDS}">
<title>Job Application Stats</title>
<script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
<style>body{{font-family:system-ui;max-width:900px;margin:2rem auto;padding:0 1rem}}
table{{width:100%;border-collapse:collapse;font-size:14px}}td,th{{border-bottom:1px solid #ddd;padding:6px;text-align:left}}</style>
</head><body>
<h1>Job Applications (last 90 days)</h1>
<p>Total emails: {len(rows)} · Updated {time.strftime('%Y-%m-%d %H:%M')}</p>
<canvas id="c" height="120"></canvas>
<table><tr><th>Company</th><th>Subject</th><th>Date</th><th>Status</th></tr>{table}</table>
<script>
new Chart(document.getElementById('c'), {{type:'bar',
  data:{{labels:{json.dumps(labels)}, datasets:[{{label:'Emails', data:{json.dumps(data)}}}]}},
  options:{{plugins:{{legend:{{display:false}}}}}}}});
</script></body></html>"""
    with open(OUT, "w", encoding="utf-8") as f:
        f.write(page)

if __name__ == "__main__":
    service = get_service()
    webbrowser.open("file://" + os.path.abspath(OUT))
    while True:
        rows = fetch_applications(service)
        render(rows)
        print(f"{len(rows)} emails processed. Next check in {REFRESH_SECONDS // 60} min.")
        time.sleep(REFRESH_SECONDS)