"""FastAPI integration tests covering /api/health, /api/meta, /api/config, and /api/quote."""

from __future__ import annotations

from fastapi.testclient import TestClient

from pike_cpq.api import create_app
from pike_cpq.launcher import find_available_port

client = TestClient(create_app())


def test_health_endpoint() -> None:
    resp = client.get("/api/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert "version" in body


def test_meta_endpoint_exposes_externalized_catalog() -> None:
    resp = client.get("/api/meta")
    assert resp.status_code == 200
    data = resp.json()
    assert data["currency"] == "GBP"
    assert len(data["materials"]) == 6
    assert len(data["bindings"]) == 3
    assert len(data["additional_requirements"]) == 3
    assert len(data["shipping_zones"]) == 3
    assert "illustrative" in data["disclaimer"].lower()


def test_config_endpoint_returns_both_separated_configs() -> None:
    resp = client.get("/api/config")
    assert resp.status_code == 200
    data = resp.json()
    assert "rules" in data
    assert "costing_data" in data
    # Verify strict separation: rules has no unit prices; costing_data has no binding max_swatches
    assert "materials" not in data["rules"]
    assert "swatch_limits" not in data["costing_data"]


def test_quote_endpoint_valid_order() -> None:
    payload = {
        "customer_name": "Suffolk Interiors Ltd",
        "project_reference": "Three-Piece Suite Book",
        "materials": [
            {"material_id": "woven_wool", "colour_count": 4},
            {"material_id": "linen_blend", "colour_count": 4},
        ],
        "book_quantity": 10,
        "swatch_size": "standard",
        "binding_type": "ring_bound",
        "quote_date": "2026-06-01",
        "required_date": "2026-06-22",
        "additional_requirements": {
            "custom_cover_embossing": False,
            "fr_certification_label": False,
            "bespoke_backing_cards": False,
        },
        "margin_pct": 35.0,
        "shipping_zone": "uk_mainland",
        "include_vat": True,
    }
    resp = client.post("/api/quote", json=payload)
    assert resp.status_code == 200
    body = resp.json()
    assert body["quote_id"].startswith("PT-20260601-")
    assert body["validation"]["is_valid"] is True
    assert body["costing"]["quote_inc_vat_gbp"] == 398.90
    assert body["sandbox_overrides_active"] is False


def test_quote_endpoint_blocks_invalid_rule_and_returns_null_costing() -> None:
    payload = {
        "materials": [{"material_id": "leatherette", "colour_count": 4}],
        "book_quantity": 10,
        "swatch_size": "standard",
        "binding_type": "waterfall",
        "quote_date": "2026-06-01",
        "required_date": "2026-06-22",
    }
    resp = client.post("/api/quote", json=payload)
    assert resp.status_code == 200
    body = resp.json()
    assert body["validation"]["is_valid"] is False
    assert body["costing"] is None
    assert any(
        e["code"] == "MATERIAL_BINDING_INCOMPATIBLE"
        for e in body["validation"]["errors"]
    )


def test_quote_endpoint_live_sandbox_overrides() -> None:
    base_payload = {
        "materials": [{"material_id": "woven_wool", "colour_count": 8}],
        "book_quantity": 10,
        "swatch_size": "standard",
        "binding_type": "ring_bound",
        "quote_date": "2026-06-01",
        "required_date": "2026-06-22",
    }
    # 1. Costing override increases price immediately
    r_default = client.post("/api/quote", json=base_payload).json()
    r_cost_override = client.post(
        "/api/quote",
        json={
            **base_payload,
            "costing_override": {
                "materials": {"woven_wool": {"swatch_unit_cost_gbp": 4.00}}
            },
        },
    ).json()
    assert r_cost_override["sandbox_overrides_active"] is True
    assert (
        r_cost_override["costing"]["quote_ex_vat_gbp"]
        > r_default["costing"]["quote_ex_vat_gbp"]
    )

    # 2. Rules override blocks previously valid 8-swatch book when max_swatches set to 6
    r_rule_override = client.post(
        "/api/quote",
        json={
            **base_payload,
            "rules_override": {"binding_rules": {"ring_bound": {"max_swatches": 6}}},
        },
    ).json()
    assert r_rule_override["validation"]["is_valid"] is False
    assert r_rule_override["costing"] is None


def test_quote_endpoint_unknown_shipping_zone_and_bad_override() -> None:
    bad_zone = {
        "materials": [{"material_id": "woven_wool", "colour_count": 6}],
        "book_quantity": 10,
        "swatch_size": "standard",
        "binding_type": "ring_bound",
        "quote_date": "2026-06-01",
        "required_date": "2026-06-22",
        "shipping_zone": "mars_colony",
    }
    resp = client.post("/api/quote", json=bad_zone)
    assert resp.status_code == 200
    body = resp.json()
    assert body["validation"]["is_valid"] is False
    assert any(e["code"] == "UNKNOWN_SHIPPING_ZONE" for e in body["validation"]["errors"])

    bad_override = {
        **bad_zone,
        "shipping_zone": "uk_mainland",
        "costing_override": {"vat_rate_pct": -50},
    }
    resp_err = client.post("/api/quote", json=bad_override)
    assert resp_err.status_code == 422


def test_find_available_port_returns_valid_port() -> None:
    port = find_available_port(preferred=0)
    assert 1024 <= port <= 65535
