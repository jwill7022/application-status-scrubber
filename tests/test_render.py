from scrubber.render import build_page


def test_company_names_are_html_escaped():
    cache = {
        "1": {
            "company": "<b>Acme</b>",
            "role": "Analyst",
            "subject": "",
            "date": "Mon, 01 Dec 2026 10:00:00 +0000",
            "status": "Applied",
        }
    }
    page = build_page(cache, updated="test")
    assert "&lt;b&gt;Acme&lt;/b&gt;" in page
    assert "<b>Acme</b>" not in page


def test_page_contains_sankey_chart_and_counts():
    cache = {
        "1": {
            "company": "Acme",
            "role": "Analyst",
            "subject": "",
            "date": "",
            "status": "Applied",
        }
    }
    page = build_page(cache, updated="test")
    assert 'type: "sankey"' in page
    assert "Applications: 1" in page
