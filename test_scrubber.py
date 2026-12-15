import scrubber
from scrubber import group_applications, build_flows, norm


def entry(company, role, status, date="Mon, 01 Dec 2026 10:00:00 +0000"):
    return {
        "company": company,
        "role": role,
        "subject": "",
        "date": date,
        "status": status,
    }


def flows_as_dict(flows):
    return {(f["from"], f["to"]): f["flow"] for f in flows}


def test_emails_for_same_role_become_one_application():
    cache = {
        "1": entry(
            "Intuit", "Software Engineer", "Applied", "Mon, 01 Dec 2026 10:00:00 +0000"
        ),
        "2": entry(
            "Intuit",
            "Software Engineer",
            "Interviewing",
            "Wed, 03 Dec 2026 10:00:00 +0000",
        ),
        "3": entry(
            "Intuit", "Software Engineer", "Rejected", "Fri, 05 Dec 2026 10:00:00 +0000"
        ),
    }
    apps = group_applications(cache)
    assert len(apps) == 1
    assert apps[0]["emails"] == 3
    assert apps[0]["status"] == "Rejected"


def test_latest_stage_wins_regardless_of_email_order():
    cache = {
        "1": entry("Acme", "Analyst", "Offer"),
        "2": entry("Acme", "Analyst", "Applied"),
    }
    apps = group_applications(cache)
    assert apps[0]["status"] == "Offer"


def test_different_roles_at_same_company_stay_separate():
    cache = {
        "1": entry("Acme", "Analyst", "Applied"),
        "2": entry("Acme", "Engineer", "Applied"),
    }
    assert len(group_applications(cache)) == 2


def test_not_job_related_emails_are_excluded():
    cache = {
        "1": entry("Newsletter", "", "Not job-related"),
        "2": entry("Acme", "Analyst", "Applied"),
    }
    apps = group_applications(cache)
    assert [a["company"] for a in apps] == ["Acme"]


def test_applied_only_counts_as_no_response_yet():
    apps = group_applications({"1": entry("Acme", "Analyst", "Applied")})
    assert flows_as_dict(build_flows(apps)) == {("Applied", "No response yet"): 1}


def test_interview_then_rejection_flows_through_interviewing():
    apps = group_applications(
        {
            "1": entry("Acme", "Analyst", "Applied"),
            "2": entry("Acme", "Analyst", "Interviewing"),
            "3": entry("Acme", "Analyst", "Rejected"),
        }
    )
    assert flows_as_dict(build_flows(apps)) == {
        ("Applied", "Interviewing"): 1,
        ("Interviewing", "Rejected"): 1,
    }


def test_direct_rejection_skips_interviewing():
    apps = group_applications(
        {
            "1": entry("Acme", "Analyst", "Applied"),
            "2": entry("Acme", "Analyst", "Rejected"),
        }
    )
    assert flows_as_dict(build_flows(apps)) == {("Applied", "Rejected"): 1}


def test_offer_after_interview_flows_through_interviewing():
    apps = group_applications(
        {
            "1": entry("Acme", "Analyst", "Interviewing"),
            "2": entry("Acme", "Analyst", "Offer"),
        }
    )
    assert flows_as_dict(build_flows(apps)) == {
        ("Applied", "Interviewing"): 1,
        ("Interviewing", "Offer"): 1,
    }


def test_norm_applies_alias(monkeypatch):
    monkeypatch.setitem(scrubber.ALIASES, "intuit careers", "intuit")
    assert norm("Intuit Careers") == "intuit"
    assert norm("  Acme ") == "acme"
