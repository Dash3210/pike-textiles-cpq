"""Pure, stateless costing & pricing engine driven exclusively by ``config/costing_data.json``."""

from __future__ import annotations

import math

from pike_cpq.config_loader import CostingConfig, VolumeDiscountTier
from pike_cpq.models import (
    ComplexityBreakdown,
    CostBreakdown,
    ExtraLineCost,
    MachineTimeBreakdown,
    MaterialLineCost,
    MaterialsBreakdown,
    QuoteRequest,
    ShippingBreakdown,
    ValidationResult,
    WorkerTimeBreakdown,
)


def _round_gbp(value: float) -> float:
    """Round monetary amounts to 2 decimal places using standard half-away-from-zero safety."""
    return round(value + 1e-12, 2)


def _select_volume_tier(
    quantity: int, tiers: tuple[VolumeDiscountTier, ...]
) -> VolumeDiscountTier:
    for tier in tiers:
        if tier.min_qty <= quantity <= tier.max_qty:
            return tier
    return tiers[-1]


def calculate_costing(
    request: QuoteRequest,
    validation: ValidationResult,
    costing: CostingConfig,
) -> CostBreakdown:
    """Compute a fully itemized production cost and customer quote.

    This engine reads ONLY ``CostingConfig`` and validated metadata from ``ValidationResult``.
    All component subtotals are rounded to 2 decimal places before summing into parent totals
    so that every displayed line item adds up with zero rounding discrepancies.
    """
    qty = request.book_quantity
    size_cfg = costing.swatch_sizes[request.swatch_size]
    binding_cfg = costing.bindings[request.binding_type]
    volume_tier = _select_volume_tier(qty, costing.volume_discount_tiers)
    discount_rate = volume_tier.discount_pct / 100.0

    # 1. Materials Breakdown
    fabric_lines: list[MaterialLineCost] = []
    fabric_gross_total = 0.0
    fabric_discount_total = 0.0
    fabric_net_total = 0.0

    swatches_per_book = 0
    weighted_handling_sum = 0.0
    cutting_run_seconds = 0.0
    mounting_run_seconds = 0.0
    swatch_weight_per_book_grams = 0.0

    for sel in request.materials:
        mat = costing.materials[sel.material_id]
        swatches_total = sel.colour_count * qty
        gross = _round_gbp(swatches_total * mat.swatch_unit_cost_gbp * size_cfg.area_multiplier)
        discount = _round_gbp(gross * discount_rate)
        net = _round_gbp(gross - discount)

        fabric_lines.append(
            MaterialLineCost(
                material_id=sel.material_id,
                material_name=mat.name,
                colour_count=sel.colour_count,
                total_swatches=swatches_total,
                unit_cost_gbp=mat.swatch_unit_cost_gbp,
                size_multiplier=size_cfg.area_multiplier,
                gross_cost_gbp=gross,
                volume_discount_gbp=discount,
                net_cost_gbp=net,
            )
        )

        fabric_gross_total = _round_gbp(fabric_gross_total + gross)
        fabric_discount_total = _round_gbp(fabric_discount_total + discount)
        fabric_net_total = _round_gbp(fabric_net_total + net)

        swatches_per_book += sel.colour_count
        weighted_handling_sum += sel.colour_count * (mat.handling_complexity - 1.0)
        cutting_run_seconds += swatches_total * mat.cutting_seconds_per_swatch
        mounting_run_seconds += swatches_total * mat.mounting_seconds_per_swatch
        swatch_weight_per_book_grams += (
            sel.colour_count
            * mat.weight_grams_per_standard_swatch
            * size_cfg.weight_multiplier
        )

    total_swatches_order = swatches_per_book * qty

    binding_gross = _round_gbp(qty * binding_cfg.unit_material_cost_gbp)
    binding_discount = _round_gbp(binding_gross * discount_rate)
    binding_net = _round_gbp(binding_gross - binding_discount)

    # Additional requirements materials & setup
    enabled_extras: list[str] = []
    if request.additional_requirements.custom_cover_embossing:
        enabled_extras.append("custom_cover_embossing")
    if request.additional_requirements.fr_certification_label:
        enabled_extras.append("fr_certification_label")
    if request.additional_requirements.bespoke_backing_cards:
        enabled_extras.append("bespoke_backing_cards")

    extras_lines: list[ExtraLineCost] = []
    extras_total = 0.0
    extras_complexity_add = 0.0
    extras_worker_seconds = 0.0
    extras_machine_setup_minutes = 0.0
    extras_machine_run_seconds = 0.0

    for req_id in enabled_extras:
        req_cfg = costing.additional_requirements[req_id]
        unit_total = _round_gbp(qty * req_cfg.unit_cost_gbp)
        line_total = _round_gbp(req_cfg.setup_cost_gbp + unit_total)
        extras_lines.append(
            ExtraLineCost(
                requirement_id=req_id,
                label=req_cfg.label,
                setup_cost_gbp=req_cfg.setup_cost_gbp,
                unit_cost_total_gbp=unit_total,
                total_cost_gbp=line_total,
            )
        )
        extras_total = _round_gbp(extras_total + line_total)
        extras_complexity_add += req_cfg.complexity_weight
        extras_worker_seconds += (
            qty * req_cfg.worker_seconds_per_book
            + total_swatches_order * req_cfg.worker_seconds_per_swatch
        )
        extras_machine_setup_minutes += req_cfg.machine_setup_minutes
        extras_machine_run_seconds += qty * req_cfg.machine_seconds_per_book

    total_materials = _round_gbp(fabric_net_total + binding_net + extras_total)

    materials_breakdown = MaterialsBreakdown(
        fabric_lines=tuple(fabric_lines),
        fabric_gross_gbp=fabric_gross_total,
        volume_discount_tier_label=volume_tier.label,
        volume_discount_pct=volume_tier.discount_pct,
        fabric_discount_gbp=fabric_discount_total,
        fabric_net_gbp=fabric_net_total,
        binding_label=binding_cfg.label,
        binding_gross_gbp=binding_gross,
        binding_discount_gbp=binding_discount,
        binding_net_gbp=binding_net,
        extras_lines=tuple(extras_lines),
        extras_total_gbp=extras_total,
        total_materials_gbp=total_materials,
    )

    # 2. Complexity Factor
    cm = costing.complexity_model
    distinct_add = (
        max(0, validation.distinct_materials_count - 1) * cm.per_distinct_material_above_one
    )
    colour_add = (
        max(0, swatches_per_book - cm.colour_variety_free_threshold)
        * cm.per_colour_above_threshold
    )
    heavy_add = validation.heavyweight_materials_count * cm.heavyweight_material_surcharge
    handling_add = weighted_handling_sum / swatches_per_book if swatches_per_book > 0 else 0.0

    raw_factor = (
        cm.base_factor
        + distinct_add
        + colour_add
        + heavy_add
        + handling_add
        + extras_complexity_add
    )
    applied_factor = min(cm.max_complexity_factor, round(raw_factor, 4))

    complexity_breakdown = ComplexityBreakdown(
        base_factor=cm.base_factor,
        distinct_materials_add=round(distinct_add, 4),
        colour_variety_add=round(colour_add, 4),
        heavyweight_materials_add=round(heavy_add, 4),
        material_handling_add=round(handling_add, 4),
        additional_requirements_add=round(extras_complexity_add, 4),
        raw_factor=round(raw_factor, 4),
        applied_factor=applied_factor,
        capped_at_max=raw_factor > cm.max_complexity_factor,
    )

    # 3. Worker Time & Cost
    lr = costing.labour_rates
    cutting_setup_h = (
        lr.cutting_setup_minutes_base
        + validation.distinct_materials_count * lr.cutting_setup_minutes_per_distinct_material
    ) / 60.0
    mounting_setup_h = lr.mounting_setup_minutes_base / 60.0
    qa_setup_h = lr.qa_setup_minutes / 60.0
    base_setup_h = cutting_setup_h + mounting_setup_h + qa_setup_h

    cutting_run_h = cutting_run_seconds / 3600.0
    mounting_run_h = mounting_run_seconds / 3600.0
    binding_run_h = (qty * binding_cfg.binding_seconds_per_book) / 3600.0
    qa_run_h = (qty * lr.qa_seconds_per_book) / 3600.0
    extras_run_h = extras_worker_seconds / 3600.0

    base_run_h = cutting_run_h + mounting_run_h + binding_run_h + qa_run_h + extras_run_h
    adjusted_run_h = base_run_h * applied_factor
    total_worker_h = base_setup_h + adjusted_run_h
    worker_cost = _round_gbp(total_worker_h * lr.worker_hourly_rate_gbp)

    worker_breakdown = WorkerTimeBreakdown(
        cutting_setup_hours=round(cutting_setup_h, 4),
        cutting_run_hours=round(cutting_run_h, 4),
        mounting_setup_hours=round(mounting_setup_h, 4),
        mounting_run_hours=round(mounting_run_h, 4),
        binding_run_hours=round(binding_run_h, 4),
        qa_setup_hours=round(qa_setup_h, 4),
        qa_run_hours=round(qa_run_h, 4),
        extras_run_hours=round(extras_run_h, 4),
        base_setup_hours=round(base_setup_h, 4),
        base_run_hours=round(base_run_h, 4),
        complexity_adjusted_run_hours=round(adjusted_run_h, 4),
        total_hours=round(total_worker_h, 4),
        hourly_rate_gbp=lr.worker_hourly_rate_gbp,
        total_cost_gbp=worker_cost,
    )

    # 4. Machine Time & Cost
    mr = costing.machine_rates
    m_cut_setup_h = mr.cutting_machine_setup_minutes_base / 60.0
    m_cut_run_h = (total_swatches_order * mr.cutting_machine_seconds_per_swatch) / 3600.0
    m_cut_total_h = m_cut_setup_h + m_cut_run_h
    m_cut_cost = _round_gbp(m_cut_total_h * mr.cutting_machine_hourly_rate_gbp)

    m_bind_setup_h = (binding_cfg.machine_setup_minutes + extras_machine_setup_minutes) / 60.0
    m_bind_run_h = (
        qty * binding_cfg.machine_seconds_per_book + extras_machine_run_seconds
    ) / 3600.0
    m_bind_total_h = m_bind_setup_h + m_bind_run_h
    m_bind_cost = _round_gbp(m_bind_total_h * mr.binding_embossing_machine_hourly_rate_gbp)

    machine_total_cost = _round_gbp(m_cut_cost + m_bind_cost)

    machine_breakdown = MachineTimeBreakdown(
        cutting_setup_hours=round(m_cut_setup_h, 4),
        cutting_run_hours=round(m_cut_run_h, 4),
        cutting_total_hours=round(m_cut_total_h, 4),
        cutting_hourly_rate_gbp=mr.cutting_machine_hourly_rate_gbp,
        cutting_cost_gbp=m_cut_cost,
        binding_embossing_setup_hours=round(m_bind_setup_h, 4),
        binding_embossing_run_hours=round(m_bind_run_h, 4),
        binding_embossing_total_hours=round(m_bind_total_h, 4),
        binding_embossing_hourly_rate_gbp=mr.binding_embossing_machine_hourly_rate_gbp,
        binding_embossing_cost_gbp=m_bind_cost,
        total_hours=round(m_cut_total_h + m_bind_total_h, 4),
        total_cost_gbp=machine_total_cost,
    )

    # 5. Base Cost, Urgency Surcharge & Margin
    base_production_cost = _round_gbp(total_materials + worker_cost + machine_total_cost)
    urgency_key = validation.schedule.urgency_tier
    urgency_cfg = costing.urgency_surcharges.get(
        urgency_key, costing.urgency_surcharges["standard"]
    )
    urgency_surcharge = _round_gbp(base_production_cost * (urgency_cfg.surcharge_pct / 100.0))
    total_base_cost = _round_gbp(base_production_cost + urgency_surcharge)

    margin_pct = validation.effective_margin_pct
    margin_gbp = _round_gbp(total_base_cost * (margin_pct / 100.0))
    subtotal_before_shipping = _round_gbp(total_base_cost + margin_gbp)

    # 6. Shipping (weight, cartons, zone & urgency)
    ship_cfg = costing.shipping
    zone_cfg = ship_cfg.zones[request.shipping_zone]
    weight_per_book_g = binding_cfg.base_weight_grams + swatch_weight_per_book_grams
    cartons = math.ceil(qty / ship_cfg.books_per_carton)
    total_weight_kg = (
        qty * weight_per_book_g + cartons * ship_cfg.packaging_weight_grams_per_carton
    ) / 1000.0

    free_shipping_applied = (
        urgency_key == "standard"
        and zone_cfg.free_shipping_threshold_gbp is not None
        and subtotal_before_shipping >= zone_cfg.free_shipping_threshold_gbp
    )
    weight_fee = _round_gbp(total_weight_kg * zone_cfg.per_kg_gbp)
    if free_shipping_applied:
        total_shipping = 0.0
    else:
        total_shipping = _round_gbp(
            (zone_cfg.base_fee_gbp + total_weight_kg * zone_cfg.per_kg_gbp)
            * urgency_cfg.shipping_multiplier
        )

    shipping_breakdown = ShippingBreakdown(
        zone_id=request.shipping_zone,
        zone_label=zone_cfg.label,
        weight_per_book_grams=round(weight_per_book_g, 2),
        cartons_required=cartons,
        total_weight_kg=round(total_weight_kg, 3),
        base_fee_gbp=zone_cfg.base_fee_gbp,
        weight_fee_gbp=weight_fee,
        urgency_multiplier=urgency_cfg.shipping_multiplier,
        free_shipping_applied=free_shipping_applied,
        total_shipping_gbp=total_shipping,
    )

    # 7. Final Customer Quote & VAT
    quote_ex_vat = _round_gbp(subtotal_before_shipping + total_shipping)
    vat_gbp = (
        _round_gbp(quote_ex_vat * (costing.vat_rate_pct / 100.0))
        if request.include_vat
        else 0.0
    )
    quote_inc_vat = _round_gbp(quote_ex_vat + vat_gbp)

    return CostBreakdown(
        currency=costing.currency,
        currency_symbol=costing.currency_symbol,
        disclaimer=costing.disclaimer,
        book_quantity=qty,
        swatches_per_book=swatches_per_book,
        total_swatches_order=total_swatches_order,
        materials=materials_breakdown,
        complexity=complexity_breakdown,
        worker_time=worker_breakdown,
        machine_time=machine_breakdown,
        base_production_cost_gbp=base_production_cost,
        urgency_tier=urgency_key,
        urgency_label=urgency_cfg.label,
        urgency_surcharge_pct=urgency_cfg.surcharge_pct,
        urgency_surcharge_gbp=urgency_surcharge,
        total_base_cost_gbp=total_base_cost,
        margin_pct=margin_pct,
        margin_gbp=margin_gbp,
        subtotal_before_shipping_gbp=subtotal_before_shipping,
        shipping=shipping_breakdown,
        quote_ex_vat_gbp=quote_ex_vat,
        include_vat=request.include_vat,
        vat_rate_pct=costing.vat_rate_pct,
        vat_gbp=vat_gbp,
        quote_inc_vat_gbp=quote_inc_vat,
        unit_price_ex_vat_gbp=_round_gbp(quote_ex_vat / qty),
        unit_price_inc_vat_gbp=_round_gbp(quote_inc_vat / qty),
    )
