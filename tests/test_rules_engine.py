"""Unit tests for the pure business rules engine (config/rules.json + rules_engine.py)."""

from __future__ import annotations

from datetime import date

import pytest

from pike_cpq.config_loader import load_rules_config
from pike_cpq.models import AdditionalRequirements, MaterialSelection, QuoteRequest
from pike_cpq.rules_engine import add_working_days, count_working_days, evaluate_rules


def _base_request(**overrides: object) -> QuoteRequest:
    defaults: dict[str, object] = {
        "customer_name": "Suffolk Interiors Ltd",
        "project_reference": "Three-Piece Suite Autumn Book",
        "materials": (
            MaterialSelection(material_id="woven_wool", colour_count=4),
            MaterialSelection(material_id="linen_blend", colour_count=4),
        ),
        "book_quantity": 25,
        "swatch_size": "standard",
        "binding_type": "ring_bound",
        "quote_date": date(2026, 6, 1),  # Monday
        "required_date": date(2026, 6, 22),  # 15 working days later
        "additional_requirements": AdditionalRequirements(),
        "margin_pct": 35.0,
        "shipping_zone": "uk_mainland",
        "include_vat": True,
    }
    defaults.update(overrides)
    return QuoteRequest(**defaults)  # type: ignore[arg-type]


def test_working_days_helpers_skip_weekends() -> None:
    # Mon 2026-06-01 to Mon 2026-06-15 is exactly 10 working days
    assert count_working_days(date(2026, 6, 1), date(2026, 6, 15)) == 10
    assert add_working_days(date(2026, 6, 1), 10) == date(2026, 6, 15)
    # Past date returns negative working days
    assert count_working_days(date(2026, 6, 10), date(2026, 6, 8)) == -2


def test_valid_standard_three_piece_suite_quote() -> None:
    rules = load_rules_config()
    req = _base_request()
    result = evaluate_rules(req, rules)

    assert result.is_valid is True
    assert result.errors == ()
    assert result.total_swatches_per_book == 8
    assert result.distinct_materials_count == 2
    assert result.heavyweight_materials_count == 1
    assert result.schedule.urgency_tier == "standard"
    assert result.requires_manager_approval is False


def test_swatch_limit_enforced_per_binding_type() -> None:
    rules = load_rules_config()

    # 25 swatches fails ring_bound (max 24)
    too_many_ring = _base_request(
        materials=(
            MaterialSelection(material_id="woven_wool", colour_count=13),
            MaterialSelection(material_id="linen_blend", colour_count=12),
        ),
        binding_type="ring_bound",
    )
    res_ring = evaluate_rules(too_many_ring, rules)
    assert res_ring.is_valid is False
    assert any(e.code == "MAX_SWATCHES_EXCEEDED" for e in res_ring.errors)

    # Same 25 swatches succeeds on waterfall (max 36)
    ok_waterfall = _base_request(
        materials=(
            MaterialSelection(material_id="woven_wool", colour_count=13),
            MaterialSelection(material_id="linen_blend", colour_count=12),
        ),
        binding_type="waterfall",
    )
    res_water = evaluate_rules(ok_waterfall, rules)
    assert res_water.is_valid is True


def test_disallowed_material_binding_combination() -> None:
    rules = load_rules_config()
    req = _base_request(
        materials=(MaterialSelection(material_id="leatherette", colour_count=4),),
        binding_type="waterfall",
    )
    result = evaluate_rules(req, rules)
    assert result.is_valid is False
    assert any(e.code == "MATERIAL_BINDING_INCOMPATIBLE" for e in result.errors)


def test_waterfall_rejects_cover_embossing() -> None:
    rules = load_rules_config()
    req = _base_request(
        binding_type="waterfall",
        additional_requirements=AdditionalRequirements(custom_cover_embossing=True),
    )
    result = evaluate_rules(req, rules)
    assert result.is_valid is False
    assert any(e.code == "EMBOSSING_NOT_SUPPORTED" for e in result.errors)


def test_book_quantity_bounds_and_high_volume_approval() -> None:
    rules = load_rules_config()

    zero_books = _base_request(book_quantity=0)
    assert any(
        e.code == "BOOK_QUANTITY_OUT_OF_RANGE"
        for e in evaluate_rules(zero_books, rules).errors
    )

    over_max = _base_request(book_quantity=3000)
    assert any(
        e.code == "BOOK_QUANTITY_OUT_OF_RANGE"
        for e in evaluate_rules(over_max, rules).errors
    )

    high_vol = _base_request(book_quantity=600, required_date=date(2026, 7, 1))
    res_high = evaluate_rules(high_vol, rules)
    assert res_high.is_valid is True
    assert res_high.requires_manager_approval is True
    assert any(w.code == "HIGH_VOLUME_APPROVAL" for w in res_high.warnings)


def test_lead_time_standard_express_and_impossible_with_extras() -> None:
    rules = load_rules_config()

    # Base standard = 10 wd, express = 5 wd.
    # With embossing (+2) & FR (+1): standard = 13, express = 8.
    extras = AdditionalRequirements(custom_cover_embossing=True, fr_certification_label=True)

    # 10 working days available -> below 13 standard, >= 8 express -> EXPRESS + warning
    express_req = _base_request(
        quote_date=date(2026, 6, 1),
        required_date=date(2026, 6, 15),  # 10 working days
        additional_requirements=extras,
    )
    res_exp = evaluate_rules(express_req, rules)
    assert res_exp.is_valid is True
    assert res_exp.schedule.urgency_tier == "express"
    assert res_exp.schedule.standard_lead_days_required == 13
    assert res_exp.schedule.express_lead_days_required == 8
    assert any(w.code == "EXPRESS_RUSH_PRODUCTION" for w in res_exp.warnings)

    # 6 working days available -> below 8 express -> IMPOSSIBLE error
    impossible_req = _base_request(
        quote_date=date(2026, 6, 1),
        required_date=date(2026, 6, 9),  # 6 working days
        additional_requirements=extras,
    )
    res_imp = evaluate_rules(impossible_req, rules)
    assert res_imp.is_valid is False
    assert res_imp.schedule.urgency_tier == "impossible"
    assert any(e.code == "LEAD_TIME_IMPOSSIBLE" for e in res_imp.errors)


def test_margin_guardrails() -> None:
    rules = load_rules_config()

    too_low = _base_request(margin_pct=10.0)
    res_low = evaluate_rules(too_low, rules)
    assert res_low.is_valid is False
    assert any(e.code == "MARGIN_BELOW_MINIMUM" for e in res_low.errors)

    approval_band = _base_request(margin_pct=20.0)
    res_mid = evaluate_rules(approval_band, rules)
    assert res_mid.is_valid is True
    assert res_mid.requires_manager_approval is True
    assert any(w.code == "MARGIN_REQUIRES_APPROVAL" for w in res_mid.warnings)

    too_high = _base_request(margin_pct=90.0)
    res_high = evaluate_rules(too_high, rules)
    assert res_high.is_valid is False
    assert any(e.code == "MARGIN_ABOVE_MAXIMUM" for e in res_high.errors)


def test_config_override_changes_rule_without_code_change() -> None:
    # Override max swatches for ring_bound from 24 down to 6
    custom_rules = load_rules_config(
        override={"binding_rules": {"ring_bound": {"max_swatches": 6}}}
    )
    req = _base_request()  # 8 swatches
    result = evaluate_rules(req, custom_rules)
    assert result.is_valid is False
    assert any(e.code == "MAX_SWATCHES_EXCEEDED" for e in result.errors)


def test_empty_duplicate_and_unknown_materials() -> None:
    rules = load_rules_config()

    empty_req = _base_request(materials=())
    assert any(e.code == "NO_MATERIALS_SELECTED" for e in evaluate_rules(empty_req, rules).errors)

    dup_req = _base_request(
        materials=(
            MaterialSelection(material_id="woven_wool", colour_count=2),
            MaterialSelection(material_id="woven_wool", colour_count=3),
        )
    )
    assert any(e.code == "DUPLICATE_MATERIAL" for e in evaluate_rules(dup_req, rules).errors)

    unknown_req = _base_request(
        materials=(MaterialSelection(material_id="unobtanium", colour_count=2),)
    )
    assert any(e.code == "UNKNOWN_MATERIAL" for e in evaluate_rules(unknown_req, rules).errors)


@pytest.mark.parametrize("colours", [0, 17])
def test_colour_count_bounds_per_material(colours: int) -> None:
    rules = load_rules_config()
    req = _base_request(
        materials=(MaterialSelection(material_id="woven_wool", colour_count=colours),)
    )
    result = evaluate_rules(req, rules)
    assert result.is_valid is False
    assert any(e.code == "COLOURS_OUT_OF_RANGE" for e in result.errors)
