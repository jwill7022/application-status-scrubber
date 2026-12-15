import json

import anthropic

from .config import MODEL

PROMPT = """You classify emails for a job seeker's application tracker.
Reply with JSON only, no other text, in this format:
{{"company": "...", "role": "...", "status": "Applied|Interviewing|Offer|Rejected|Not job-related"}}

Use "Rejected" only if the email clearly says the applicant was not selected or is not moving forward.
Use "Not job-related" for newsletters, job alerts, marketing, and anything that is not about the applicant's own application.

From: {sender}
Subject: {subject}
Body:
{body}"""

_client = None


def _get_client():
    """Create the API client on first use, so importing this module needs no key."""
    global _client
    if _client is None:
        _client = anthropic.Anthropic()  # reads ANTHROPIC_API_KEY
    return _client


def classify(sender, subject, body):
    prompt = PROMPT.format(sender=sender, subject=subject, body=body[:4000])
    resp = _get_client().messages.create(
        model=MODEL, max_tokens=1000, messages=[{"role": "user", "content": prompt}]
    )
    text = "".join(block.text for block in resp.content if block.type == "text")
    try:
        return json.loads(text.strip())
    except json.JSONDecodeError:
        return {"company": "", "role": "", "status": "Not job-related"}
