"""UI smoke tests verifying static asset serving and zero hardcoded pricing/rules in frontend."""

from __future__ import annotations

from fastapi.testclient import TestClient

from pike_cpq.api import create_app
from pike_cpq.paths import get_static_dir

client = TestClient(create_app())


def test_root_serves_html_with_all_three_views() -> None:
    resp = client.get("/")
    assert resp.status_code == 200
    assert "text/html" in resp.headers["content-type"]
    html = resp.text
    assert "Pike Textiles" in html
    assert 'id="tab-configurator"' in html
    assert 'id="tab-printable"' in html
    assert 'id="tab-sandbox"' in html
    assert 'id="swatch-book-visual"' in html


def test_static_css_and_js_served_cleanly() -> None:
    css = client.get("/static/styles.css")
    assert css.status_code == 200
    assert "@media print" in css.text

    js = client.get("/static/app.js")
    assert js.status_code == 200
    assert "/api/meta" in js.text
    assert "/api/quote" in js.text
    assert "/api/config" in js.text


def test_frontend_js_contains_no_hardcoded_pricing_rates() -> None:
    """Architectural guard: presentation layer must not embed backend costing constants."""
    js_text = (get_static_dir() / "app.js").read_text(encoding="utf-8")
    forbidden_tokens = [
        "worker_hourly_rate_gbp = 24.5",
        "cutting_machine_hourly_rate_gbp",
        "swatch_unit_cost_gbp = 1.65",
        "base_fee_gbp = 12",
    ]
    for token in forbidden_tokens:
        assert token not in js_text
