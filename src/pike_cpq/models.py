"""Immutable domain request and response models for Pike Textiles CPQ."""

from __future__ import annotations

from datetime import date
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class FrozenModel(BaseModel):
    """Base immutable domain model."""

    model_config = ConfigDict(frozen=True)


class MaterialSelection(FrozenModel):
    """A chosen upholstery fabric and how many colourways to include per book."""

    material_id: str = Field(min_length=1)
    colour_count: int = Field(ge=0)


class AdditionalRequirements(FrozenModel):
    """Optional finishing, compliance, and presentation enhancements."""

    custom_cover_embossing: bool = False
    fr_certification_label: bool = False
    bespoke_backing_cards: bool = False


class QuoteRequest(FrozenModel):
    """Incoming CPQ configuration request from the designer UI or API client."""

    customer_name: str = Field(default="Bespoke Upholstery Client", max_length=120)
    project_reference: str = Field(
        default="Three-Piece Suite Sample Book", max_length=160
    )
    materials: tuple[MaterialSelection, ...] = Field(default_factory=tuple)
    book_quantity: int
    swatch_size: str = "standard"
    binding_type: str = "ring_bound"
    required_date: date
    quote_date: date | None = None
    additional_requirements: AdditionalRequirements = Field(
        default_factory=AdditionalRequirements
    )
    margin_pct: float | None = None
    shipping_zone: str = "uk_mainland"
    include_vat: bool = True
    rules_override: dict[str, Any] | None = None
    costing_override: dict[str, Any] | None = None


class RuleViolation(FrozenModel):
    """A structured business-rule error or advisory warning."""

    code: str
    field: str
    severity: Literal["error", "warning"]
    message: str
    rule_reference: str


class ScheduleAssessment(FrozenModel):
    """Lead-time feasibility evaluation based on working days."""

    quote_date: date
    required_date: date
    working_days_available: int
    standard_lead_days_required: int
    express_lead_days_required: int
    minimum_possible_days: int
    urgency_tier: Literal["standard", "express", "impossible"]
    earliest_standard_date: date
    earliest_express_date: date


class ValidationResult(FrozenModel):
    """Output of the pure rules engine."""

    is_valid: bool
    errors: tuple[RuleViolation, ...]
    warnings: tuple[RuleViolation, ...]
    total_swatches_per_book: int
    distinct_materials_count: int
    total_colour_varieties: int
    heavyweight_materials_count: int
    schedule: ScheduleAssessment
    effective_margin_pct: float
    requires_manager_approval: bool
    approval_reasons: tuple[str, ...]


class MaterialLineCost(FrozenModel):
    """Itemized material cost for one selected fabric."""

    material_id: str
    material_name: str
    colour_count: int
    total_swatches: int
    unit_cost_gbp: float
    size_multiplier: float
    gross_cost_gbp: float
    volume_discount_gbp: float
    net_cost_gbp: float


class ExtraLineCost(FrozenModel):
    """Itemized cost for an enabled additional requirement."""

    requirement_id: str
    label: str
    setup_cost_gbp: float
    unit_cost_total_gbp: float
    total_cost_gbp: float


class MaterialsBreakdown(FrozenModel):
    """Aggregated materials cost section."""

    fabric_lines: tuple[MaterialLineCost, ...]
    fabric_gross_gbp: float
    volume_discount_tier_label: str
    volume_discount_pct: float
    fabric_discount_gbp: float
    fabric_net_gbp: float
    binding_label: str
    binding_gross_gbp: float
    binding_discount_gbp: float
    binding_net_gbp: float
    extras_lines: tuple[ExtraLineCost, ...]
    extras_total_gbp: float
    total_materials_gbp: float


class ComplexityBreakdown(FrozenModel):
    """Transparent breakdown of the complexity factor."""

    base_factor: float
    distinct_materials_add: float
    colour_variety_add: float
    heavyweight_materials_add: float
    material_handling_add: float
    additional_requirements_add: float
    raw_factor: float
    applied_factor: float
    capped_at_max: bool


class WorkerTimeBreakdown(FrozenModel):
    """Itemized studio labour time and cost."""

    cutting_setup_hours: float
    cutting_run_hours: float
    mounting_setup_hours: float
    mounting_run_hours: float
    binding_run_hours: float
    qa_setup_hours: float
    qa_run_hours: float
    extras_run_hours: float
    base_setup_hours: float
    base_run_hours: float
    complexity_adjusted_run_hours: float
    total_hours: float
    hourly_rate_gbp: float
    total_cost_gbp: float


class MachineTimeBreakdown(FrozenModel):
    """Itemized machine setup/run time and cost."""

    cutting_setup_hours: float
    cutting_run_hours: float
    cutting_total_hours: float
    cutting_hourly_rate_gbp: float
    cutting_cost_gbp: float
    binding_embossing_setup_hours: float
    binding_embossing_run_hours: float
    binding_embossing_total_hours: float
    binding_embossing_hourly_rate_gbp: float
    binding_embossing_cost_gbp: float
    total_hours: float
    total_cost_gbp: float


class ShippingBreakdown(FrozenModel):
    """Weight- and urgency-based delivery cost calculation."""

    zone_id: str
    zone_label: str
    weight_per_book_grams: float
    cartons_required: int
    total_weight_kg: float
    base_fee_gbp: float
    weight_fee_gbp: float
    urgency_multiplier: float
    free_shipping_applied: bool
    total_shipping_gbp: float


class CostBreakdown(FrozenModel):
    """Complete itemized production cost and customer quote."""

    currency: str
    currency_symbol: str
    disclaimer: str
    book_quantity: int
    swatches_per_book: int
    total_swatches_order: int
    materials: MaterialsBreakdown
    complexity: ComplexityBreakdown
    worker_time: WorkerTimeBreakdown
    machine_time: MachineTimeBreakdown
    base_production_cost_gbp: float
    urgency_tier: str
    urgency_label: str
    urgency_surcharge_pct: float
    urgency_surcharge_gbp: float
    total_base_cost_gbp: float
    margin_pct: float
    margin_gbp: float
    subtotal_before_shipping_gbp: float
    shipping: ShippingBreakdown
    quote_ex_vat_gbp: float
    include_vat: bool
    vat_rate_pct: float
    vat_gbp: float
    quote_inc_vat_gbp: float
    unit_price_ex_vat_gbp: float
    unit_price_inc_vat_gbp: float


class QuoteResponse(FrozenModel):
    """Full API response combining rule validation and costing calculation."""

    quote_id: str
    customer_name: str
    project_reference: str
    validation: ValidationResult
    costing: CostBreakdown | None
    config_versions: dict[str, str]
    sandbox_overrides_active: bool
