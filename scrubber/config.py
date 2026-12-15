SCOPES = ["https://www.googleapis.com/auth/gmail.readonly"]
QUERY = (
    "newer_than:90d (application OR applied OR interview OR offer OR rejection OR "
    '"thank you for applying" OR position OR role OR candidate)'
)
MODEL = "claude-haiku-5-5"
REFRESH_SECONDS = 300
OUT = "applications.html"
CACHE = "classified.json"
DEMO_CACHE = "demo/demo_classified.json"

# Later stages override earlier ones when an application has several emails
RANK = {"Applied": 1, "Interviewing": 2, "Rejected": 3, "Offer": 4}

# Map company name variants to one name, e.g. "intuit careers": "intuit"
ALIASES = {}

STATUS_COLORS = {
    "Applied": "#8a8f98",
    "No response yet": "#e6b800",
    "Interviewing": "#4a90d9",
    "Offer": "#2e9e5b",
    "Rejected": "#d64545",
}
