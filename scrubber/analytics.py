from collections import Counter
from email.utils import parsedate_to_datetime

from .config import ALIASES, RANK


def norm(s):
    s = (s or "").lower().strip()
    return ALIASES.get(s, s)


def group_applications(cache):
    """Collapse all emails for one company and role into a single application."""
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
    """Turn each application's history into Sankey links between stages."""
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
