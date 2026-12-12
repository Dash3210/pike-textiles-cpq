"""Immutable Pydantic v2 schemas and loaders for externalized JSON configurations."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from pike_cpq.paths import get_config_dir


class FrozenModel(BaseModel):
    """Base immutable Pydantic model."""

    model_config = ConfigDict(frozen=True, extra="forbid")


# ---------------------------------------------------------------------------
# Rules Configuration Models (config/rules.json)
# ---------------------------------------------------------------------------


class RulesMetadata(FrozenModel):
    title: str
    disclaimer: str
    effective_date: str


class BookQuantityRules(FrozenModel):
    min_books: int = Field(ge=1)
    max_books: int = Field(ge=1)
    high_volume_approval_threshold: int = Field(ge=1)


class SwatchLimitRules(FrozenModel):
    min_swatches_per_book: int = Field(ge=1)
    max_distinct_materials: int = Field(ge=1)
    min_colours_per_material: int = Field(ge=1)
    max_colours_per_material: int = Field(ge=1)


class BindingRule(FrozenModel):
    label: str
    max_swatches: int = Field(ge=1)
    allowed_swatch_sizes: tuple[str, ...]
    disallowed_materials: tuple[str, ...]
    supports_cover_embossing: bool


class MaterialRule(FrozenModel):
    heavyweight: bool
    recommended_for_three_piece_suite: bool


class LeadTimeRules(FrozenModel):
    standard_min_working_days: int = Field(ge=1)
    express_min_working_days: int = Field(ge=1)
    impossible_min_working_days: int = Field(ge=0)
    extra_working_days_for_embossing: int = Field(ge=0)
    extra_working_days_for_fr_certification: int = Field(ge=0)
    high_volume_lead_time_threshold: int = Field(ge=1)
    extra_working_days_high_volume: int = Field(ge=0)


class MarginGuardrails(FrozenModel):
    min_margin_pct: float = Field(ge=0.0, le=100.0)
    manager_approval_below_pct: float = Field(ge=0.0, le=100.0)
    default_margin_pct: float = Field(ge=0.0, le=100.0)
    max_margin_pct: float = Field(ge=0.0, le=200.0)


class SuitePreset(FrozenModel):
    label: str
    recommended_min_swatches: int = Field(ge=1)
    description: str


class RulesConfig(FrozenModel):
    """Complete externalized business rules configuration (no pricing figures)."""

    schema_version: str
    metadata: RulesMetadata
    book_quantity: BookQuantityRules
    swatch_limits: SwatchLimitRules
    binding_rules: dict[str, BindingRule]
    material_rules: dict[str, MaterialRule]
    lead_time_rules: LeadTimeRules
    margin_guardrails: MarginGuardrails
    suite_presets: dict[str, SuitePreset]


# ---------------------------------------------------------------------------
# Costing & Pricing Data Models (config/costing_data.json)
# ---------------------------------------------------------------------------


class MaterialCost(FrozenModel):
    name: str
    category: str
    composition: str
    gsm: int = Field(ge=1)
    swatch_unit_cost_gbp: float = Field(ge=0.0)
    handling_complexity: float = Field(ge=1.0)
    cutting_seconds_per_swatch: float = Field(ge=0.0)
    mounting_seconds_per_swatch: float = Field(ge=0.0)
    weight_grams_per_standard_swatch: float = Field(ge=0.0)
    palette_hex: tuple[str, ...]


class SwatchSizeCost(FrozenModel):
    label: str
    area_multiplier: float = Field(gt=0.0)
    weight_multiplier: float = Field(gt=0.0)


class BindingCost(FrozenModel):
    label: str
    unit_material_cost_gbp: float = Field(ge=0.0)
    binding_seconds_per_book: float = Field(ge=0.0)
    machine_setup_minutes: float = Field(ge=0.0)
    machine_seconds_per_book: float = Field(ge=0.0)
    base_weight_grams: float = Field(ge=0.0)


class AdditionalRequirementCost(FrozenModel):
    label: str
    setup_cost_gbp: float = Field(ge=0.0)
    unit_cost_gbp: float = Field(ge=0.0)
    machine_setup_minutes: float = Field(ge=0.0, default=0.0)
    machine_seconds_per_book: float = Field(ge=0.0, default=0.0)
    worker_seconds_per_book: float = Field(ge=0.0, default=0.0)
    worker_seconds_per_swatch: float = Field(ge=0.0, default=0.0)
    complexity_weight: float = Field(ge=0.0, default=0.0)


class LabourRates(FrozenModel):
    worker_hourly_rate_gbp: float = Field(gt=0.0)
    cutting_setup_minutes_base: float = Field(ge=0.0)
    cutting_setup_minutes_per_distinct_material: float = Field(ge=0.0)
    mounting_setup_minutes_base: float = Field(ge=0.0)
    qa_setup_minutes: float = Field(ge=0.0)
    qa_seconds_per_book: float = Field(ge=0.0)


class MachineRates(FrozenModel):
    cutting_machine_hourly_rate_gbp: float = Field(gt=0.0)
    cutting_machine_setup_minutes_base: float = Field(ge=0.0)
    cutting_machine_seconds_per_swatch: float = Field(ge=0.0)
    binding_embossing_machine_hourly_rate_gbp: float = Field(gt=0.0)


class ComplexityModel(FrozenModel):
    base_factor: float = Field(ge=1.0)
    per_distinct_material_above_one: float = Field(ge=0.0)
    colour_variety_free_threshold: int = Field(ge=0)
    per_colour_above_threshold: float = Field(ge=0.0)
    heavyweight_material_surcharge: float = Field(ge=0.0)
    max_complexity_factor: float = Field(ge=1.0)


class VolumeDiscountTier(FrozenModel):
    min_qty: int = Field(ge=1)
    max_qty: int = Field(ge=1)
    discount_pct: float = Field(ge=0.0, le=100.0)
    label: str


class UrgencySurcharge(FrozenModel):
    label: str
    surcharge_pct: float = Field(ge=0.0)
    shipping_multiplier: float = Field(ge=1.0)


class ShippingZone(FrozenModel):
    label: str
    base_fee_gbp: float = Field(ge=0.0)
    per_kg_gbp: float = Field(ge=0.0)
    free_shipping_threshold_gbp: float | None = Field(default=None, ge=0.0)


class ShippingConfig(FrozenModel):
    zones: dict[str, ShippingZone]
    packaging_weight_grams_per_carton: float = Field(ge=0.0)
    books_per_carton: int = Field(ge=1)


class CostingConfig(FrozenModel):
    """Complete externalized costing & pricing configuration (no business validation rules)."""

    schema_version: str
    currency: str
    currency_symbol: str
    disclaimer: str
    vat_rate_pct: float = Field(ge=0.0, le=100.0)
    materials: dict[str, MaterialCost]
    swatch_sizes: dict[str, SwatchSizeCost]
    bindings: dict[str, BindingCost]
    additional_requirements: dict[str, AdditionalRequirementCost]
    labour_rates: LabourRates
    machine_rates: MachineRates
    complexity_model: ComplexityModel
    volume_discount_tiers: tuple[VolumeDiscountTier, ...]
    urgency_surcharges: dict[str, UrgencySurcharge]
    shipping: ShippingConfig


# ---------------------------------------------------------------------------
# Immutable Loaders & Deep-Merge Override Helpers
# ---------------------------------------------------------------------------


def deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    """Return a new dictionary with ``override`` recursively merged over ``base``."""
    merged: dict[str, Any] = dict(base)
    for key, value in override.items():
        if (
            key in merged
            and isinstance(merged[key], dict)
            and isinstance(value, dict)
        ):
            merged[key] = deep_merge(merged[key], value)
        else:
            merged[key] = value
    return merged


def load_rules_config(
    path: Path | None = None,
    override: dict[str, Any] | None = None,
) -> RulesConfig:
    """Load and validate ``rules.json`` into an immutable ``RulesConfig``."""
    target = path or (get_config_dir() / "rules.json")
    raw: dict[str, Any] = json.loads(target.read_text(encoding="utf-8"))
    if override:
        raw = deep_merge(raw, override)
    return RulesConfig.model_validate(raw)


def load_costing_config(
    path: Path | None = None,
    override: dict[str, Any] | None = None,
) -> CostingConfig:
    """Load and validate ``costing_data.json`` into an immutable ``CostingConfig``."""
    target = path or (get_config_dir() / "costing_data.json")
    raw: dict[str, Any] = json.loads(target.read_text(encoding="utf-8"))
    if override:
        raw = deep_merge(raw, override)
    return CostingConfig.model_validate(raw)
