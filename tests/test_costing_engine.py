"""Unit tests for the pure costing & pricing engine (costing_data.json + costing_engine.py)."""

from __future__ import annotations

from datetime import date

import pytest

from pike_cpq.config_loader import load_costing_config, load_rules_config
from pike_cpq.costing_engine import calculate_costing
from pike_cpq.models import AdditionalRequirements, MaterialSelection, QuoteRequest
from pike_cpq.rules_engine import evaluate_rules


def _make_request(**overrides: object) -> QuoteRequest:
    defaults: dict[str, object] = {
        "customer_name": "Suffolk Interiors Ltd",
        "project_reference": "Three-Piece Suite Reference Quote",
        "materials": (
            MaterialSelection(material_id="woven_wool", colour_count=4),
            MaterialSelection(material_id="linen_blend", colour_count=4),
        ),
        "book_quantity": 10,
        "swatch_size": "standard",
        "binding_type": "ring_bound",
        "quote_date": date(2026, 6, 1),
        "required_date": date(2026, 6, 22),
        "additional_requirements": AdditionalRequirements(),
        "margin_pct": 35.0,
        "shipping_zone": "uk_mainland",
        "include_vat": True,
    }
    defaults.update(overrides)
    return QuoteRequest(**defaults)  # type: ignore[arg-type]


def test_hand_verified_reference_calculation() -> None:
    """Every penny verified by hand against config/costing_data.json."""
    rules = load_rules_config()
    costing_cfg = load_costing_config()
    req = _make_request()

    validation = evaluate_rules(req, rules)
    assert validation.is_valid is True

    result = calculate_costing(req, validation, costing_cfg)

    # Materials: 40*1.65 (66.00) + 40*1.35 (54.00) + 10*3.80 (38.00) = 158.00
    assert result.materials.fabric_gross_gbp == pytest.approx(120.00)
    assert result.materials.volume_discount_pct == pytest.approx(0.0)
    assert result.materials.binding_net_gbp == pytest.approx(38.00)
    assert result.materials.total_materials_gbp == pytest.approx(158.00)

    # Complexity: 1.0 + 0.04 + 0.06 + 0.03 + 0.125 = 1.255
    assert result.complexity.applied_factor == pytest.approx(1.255)
    assert result.complexity.capped_at_max is False

    # Worker time: setup 47/60 h + run (3800/3600)*1.255 h = 2.1081 h -> £51.65
    assert result.worker_time.total_hours == pytest.approx(2.1081, abs=1e-4)
    assert result.worker_time.total_cost_gbp == pytest.approx(51.65)

    # Machine time: cutting 0.30h * 38 = 11.40; binding 0.3194h * 44 = 14.06 -> 25.46
    assert result.machine_time.cutting_cost_gbp == pytest.approx(11.40)
    assert result.machine_time.binding_embossing_cost_gbp == pytest.approx(14.06)
    assert result.machine_time.total_cost_gbp == pytest.approx(25.46)

    # Base cost = 158.00 + 51.65 + 25.46 = 235.11
    assert result.base_production_cost_gbp == pytest.approx(235.11)
    assert result.urgency_surcharge_gbp == pytest.approx(0.00)
    assert result.total_base_cost_gbp == pytest.approx(235.11)

    # Margin 35% of 235.11 = 82.29 -> subtotal 317.40
    assert result.margin_gbp == pytest.approx(82.29)
    assert result.subtotal_before_shipping_gbp == pytest.approx(317.40)

    # Shipping: 10 * 273.2g + 450g = 3.182 kg -> 12.00 + 3.182 * 0.95 = 15.02
    assert result.shipping.cartons_required == 1
    assert result.shipping.total_weight_kg == pytest.approx(3.182, abs=1e-3)
    assert result.shipping.total_shipping_gbp == pytest.approx(15.02)

    # Quote totals: ex VAT 332.42, VAT 20% = 66.48, inc VAT = 398.90
    assert result.quote_ex_vat_gbp == pytest.approx(332.42)
    assert result.vat_gbp == pytest.approx(66.48)
    assert result.quote_inc_vat_gbp == pytest.approx(398.90)
    assert result.unit_price_ex_vat_gbp == pytest.approx(33.24)
    assert result.unit_price_inc_vat_gbp == pytest.approx(39.89)


def test_volume_discount_and_free_shipping_threshold() -> None:
    rules = load_rules_config()
    costing_cfg = load_costing_config()
    req = _make_request(
        book_quantity=150,
        required_date=date(2026, 7, 1),
    )
    validation = evaluate_rules(req, rules)
    result = calculate_costing(req, validation, costing_cfg)

    assert result.materials.volume_discount_pct == pytest.approx(12.0)
    assert result.shipping.free_shipping_applied is True
    assert result.shipping.total_shipping_gbp == pytest.approx(0.00)


def test_express_urgency_surcharge_and_shipping_multiplier() -> None:
    rules = load_rules_config()
    costing_cfg = load_costing_config()
    req = _make_request(
        quote_date=date(2026, 6, 1),
        required_date=date(2026, 6, 9),  # 6 working days -> express
    )
    validation = evaluate_rules(req, rules)
    assert validation.schedule.urgency_tier == "express"

    result = calculate_costing(req, validation, costing_cfg)
    assert result.urgency_surcharge_pct == pytest.approx(18.0)
    assert result.urgency_surcharge_gbp == pytest.approx(
        round(result.base_production_cost_gbp * 0.18, 2)
    )
    # Express disables free shipping and multiplies shipping by 1.65
    assert result.shipping.urgency_multiplier == pytest.approx(1.65)
    assert result.shipping.free_shipping_applied is False


def test_additional_requirements_and_vat_toggle() -> None:
    rules = load_rules_config()
    costing_cfg = load_costing_config()
    req = _make_request(
        additional_requirements=AdditionalRequirements(
            custom_cover_embossing=True,
            fr_certification_label=True,
            bespoke_backing_cards=True,
        ),
        include_vat=False,
    )
    validation = evaluate_rules(req, rules)
    result = calculate_costing(req, validation, costing_cfg)

    assert len(result.materials.extras_lines) == 3
    assert result.complexity.additional_requirements_add == pytest.approx(0.19)
    assert result.vat_gbp == pytest.approx(0.00)
    assert result.quote_inc_vat_gbp == pytest.approx(result.quote_ex_vat_gbp)


def test_costing_override_updates_price_with_zero_code_change() -> None:
    rules = load_rules_config()
    default_cfg = load_costing_config()
    doubled_wool_cfg = load_costing_config(
        override={"materials": {"woven_wool": {"swatch_unit_cost_gbp": 3.30}}}
    )
    req = _make_request()
    validation = evaluate_rules(req, rules)

    base_res = calculate_costing(req, validation, default_cfg)
    override_res = calculate_costing(req, validation, doubled_wool_cfg)

    # 40 woven wool swatches increased by £1.65 each = +£66.00 materials
    assert override_res.materials.total_materials_gbp == pytest.approx(
        base_res.materials.total_materials_gbp + 66.00
    )
    assert override_res.quote_ex_vat_gbp > base_res.quote_ex_vat_gbp
