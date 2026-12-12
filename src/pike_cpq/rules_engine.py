"""Pure, stateless business rules engine driven exclusively by ``config/rules.json``."""

from __future__ import annotations

from datetime import date, timedelta

from pike_cpq.config_loader import RulesConfig
from pike_cpq.models import (
    QuoteRequest,
    RuleViolation,
    ScheduleAssessment,
    ValidationResult,
)


def count_working_days(start: date, end: date) -> int:
    """Count weekday (Mon–Fri) working days between ``start`` and ``end``."""
    if start == end:
        return 0
    step = 1 if end > start else -1
    current = start
    working = 0
    while current != end:
        current += timedelta(days=step)
        if current.weekday() < 5:
            working += step
    return working


def add_working_days(start: date, working_days: int) -> date:
    """Advance ``start`` by ``working_days`` weekdays (Mon–Fri)."""
    current = start
    remaining = max(0, working_days)
    while remaining > 0:
        current += timedelta(days=1)
        if current.weekday() < 5:
            remaining -= 1
    return current


def evaluate_rules(request: QuoteRequest, rules: RulesConfig) -> ValidationResult:
    """Evaluate all declarative business rules against a ``QuoteRequest``.

    This engine reads ONLY ``RulesConfig`` and contains zero pricing or costing math.
    """
    errors: list[RuleViolation] = []
    warnings: list[RuleViolation] = []
    approval_reasons: list[str] = []

    # 1. Book quantity guardrails
    qty_rules = rules.book_quantity
    if request.book_quantity < qty_rules.min_books or request.book_quantity > qty_rules.max_books:
        errors.append(
            RuleViolation(
                code="BOOK_QUANTITY_OUT_OF_RANGE",
                field="book_quantity",
                severity="error",
                message=(
                    f"Order quantity ({request.book_quantity}) must be between "
                    f"{qty_rules.min_books} and {qty_rules.max_books} sample books."
                ),
                rule_reference="rules.book_quantity",
            )
        )
    elif request.book_quantity >= qty_rules.high_volume_approval_threshold:
        msg = (
            f"High-volume order ({request.book_quantity} books ≥ "
            f"{qty_rules.high_volume_approval_threshold}) requires Production Manager sign-off."
        )
        warnings.append(
            RuleViolation(
                code="HIGH_VOLUME_APPROVAL",
                field="book_quantity",
                severity="warning",
                message=msg,
                rule_reference="rules.book_quantity.high_volume_approval_threshold",
            )
        )
        approval_reasons.append(msg)

    # 2. Binding type & swatch size compatibility
    binding_rule = rules.binding_rules.get(request.binding_type)
    if binding_rule is None:
        errors.append(
            RuleViolation(
                code="UNKNOWN_BINDING_TYPE",
                field="binding_type",
                severity="error",
                message=f"Binding type '{request.binding_type}' is not configured in rules.json.",
                rule_reference="rules.binding_rules",
            )
        )
    else:
        if request.swatch_size not in binding_rule.allowed_swatch_sizes:
            errors.append(
                RuleViolation(
                    code="SWATCH_SIZE_NOT_ALLOWED",
                    field="swatch_size",
                    severity="error",
                    message=(
                        f"Swatch size '{request.swatch_size}' is not permitted for "
                        f"{binding_rule.label}."
                    ),
                    rule_reference=f"rules.binding_rules.{request.binding_type}.allowed_swatch_sizes",
                )
            )
        if (
            request.additional_requirements.custom_cover_embossing
            and not binding_rule.supports_cover_embossing
        ):
            errors.append(
                RuleViolation(
                    code="EMBOSSING_NOT_SUPPORTED",
                    field="additional_requirements.custom_cover_embossing",
                    severity="error",
                    message=(
                        f"{binding_rule.label} does not support custom cover foil embossing. "
                        "Select Ring-Bound or Hardback binding instead."
                    ),
                    rule_reference=f"rules.binding_rules.{request.binding_type}.supports_cover_embossing",
                )
            )

    # 3. Materials & colour varieties
    swatch_limits = rules.swatch_limits
    seen_materials: set[str] = set()
    total_swatches = 0
    heavyweight_count = 0

    if not request.materials:
        errors.append(
            RuleViolation(
                code="NO_MATERIALS_SELECTED",
                field="materials",
                severity="error",
                message="Select at least one upholstery material for the sample book.",
                rule_reference="rules.swatch_limits.min_swatches_per_book",
            )
        )
    else:
        if len(request.materials) > swatch_limits.max_distinct_materials:
            errors.append(
                RuleViolation(
                    code="MAX_DISTINCT_MATERIALS_EXCEEDED",
                    field="materials",
                    severity="error",
                    message=(
                        f"Selected {len(request.materials)} distinct fabrics; maximum allowed is "
                        f"{swatch_limits.max_distinct_materials}."
                    ),
                    rule_reference="rules.swatch_limits.max_distinct_materials",
                )
            )

        for sel in request.materials:
            if sel.material_id in seen_materials:
                errors.append(
                    RuleViolation(
                        code="DUPLICATE_MATERIAL",
                        field="materials",
                        severity="error",
                        message=f"Material '{sel.material_id}' is listed more than once.",
                        rule_reference="rules.material_rules",
                    )
                )
                continue
            seen_materials.add(sel.material_id)

            mat_rule = rules.material_rules.get(sel.material_id)
            if mat_rule is None:
                errors.append(
                    RuleViolation(
                        code="UNKNOWN_MATERIAL",
                        field="materials",
                        severity="error",
                        message=f"Material '{sel.material_id}' is not defined in rules.json.",
                        rule_reference="rules.material_rules",
                    )
                )
                continue

            if mat_rule.heavyweight:
                heavyweight_count += 1

            if (
                sel.colour_count < swatch_limits.min_colours_per_material
                or sel.colour_count > swatch_limits.max_colours_per_material
            ):
                errors.append(
                    RuleViolation(
                        code="COLOURS_OUT_OF_RANGE",
                        field=f"materials.{sel.material_id}",
                        severity="error",
                        message=(
                            f"Colour count for '{sel.material_id}' ({sel.colour_count}) must be "
                            f"between {swatch_limits.min_colours_per_material} and "
                            f"{swatch_limits.max_colours_per_material}."
                        ),
                        rule_reference="rules.swatch_limits",
                    )
                )

            if binding_rule is not None and sel.material_id in binding_rule.disallowed_materials:
                errors.append(
                    RuleViolation(
                        code="MATERIAL_BINDING_INCOMPATIBLE",
                        field=f"materials.{sel.material_id}",
                        severity="error",
                        message=(
                            f"Material '{sel.material_id}' cannot be mounted in a "
                            f"{binding_rule.label} due to fabric rigidity/drape limits."
                        ),
                        rule_reference=f"rules.binding_rules.{request.binding_type}.disallowed_materials",
                    )
                )

            total_swatches += sel.colour_count

    # 4. Total swatches per book constraints
    if total_swatches < swatch_limits.min_swatches_per_book and request.materials:
        errors.append(
            RuleViolation(
                code="MIN_SWATCHES_NOT_MET",
                field="materials",
                severity="error",
                message=(
                    f"Sample book must contain at least {swatch_limits.min_swatches_per_book} "
                    "swatch."
                ),
                rule_reference="rules.swatch_limits.min_swatches_per_book",
            )
        )

    if binding_rule is not None and total_swatches > binding_rule.max_swatches:
        errors.append(
            RuleViolation(
                code="MAX_SWATCHES_EXCEEDED",
                field="materials",
                severity="error",
                message=(
                    f"Total swatches per book ({total_swatches}) exceeds the "
                    f"{binding_rule.label} limit of {binding_rule.max_swatches} swatches."
                ),
                rule_reference=f"rules.binding_rules.{request.binding_type}.max_swatches",
            )
        )

    suite_preset = rules.suite_presets.get("three_piece_suite")
    if (
        suite_preset is not None
        and 0 < total_swatches < suite_preset.recommended_min_swatches
    ):
        warnings.append(
            RuleViolation(
                code="BELOW_SUITE_RECOMMENDATION",
                field="materials",
                severity="warning",
                message=(
                    f"Three-piece upholstery suites typically include at least "
                    f"{suite_preset.recommended_min_swatches} swatches (primary, accent, trim)."
                ),
                rule_reference="rules.suite_presets.three_piece_suite",
            )
        )

    # 5. Lead-time & capacity schedule assessment
    quote_date = request.quote_date or date.today()
    lt = rules.lead_time_rules
    extra_days = 0
    if request.additional_requirements.custom_cover_embossing:
        extra_days += lt.extra_working_days_for_embossing
    if request.additional_requirements.fr_certification_label:
        extra_days += lt.extra_working_days_for_fr_certification
    if request.book_quantity >= lt.high_volume_lead_time_threshold:
        extra_days += lt.extra_working_days_high_volume

    standard_req = lt.standard_min_working_days + extra_days
    express_req = lt.express_min_working_days + extra_days
    working_days_available = count_working_days(quote_date, request.required_date)
    earliest_standard = add_working_days(quote_date, standard_req)
    earliest_express = add_working_days(quote_date, express_req)

    if working_days_available >= standard_req:
        urgency_tier: str = "standard"
    elif working_days_available >= express_req:
        urgency_tier = "express"
        warnings.append(
            RuleViolation(
                code="EXPRESS_RUSH_PRODUCTION",
                field="required_date",
                severity="warning",
                message=(
                    f"Required in {working_days_available} working days (standard requires "
                    f"{standard_req}). Express rush surcharge and studio overtime capacity apply."
                ),
                rule_reference="rules.lead_time_rules.express_min_working_days",
            )
        )
    else:
        urgency_tier = "impossible"
        errors.append(
            RuleViolation(
                code="LEAD_TIME_IMPOSSIBLE",
                field="required_date",
                severity="error",
                message=(
                    f"Only {working_days_available} working days available; minimum express "
                    f"lead time for this specification is {express_req} working days "
                    f"(earliest feasible date: {earliest_express.isoformat()})."
                ),
                rule_reference="rules.lead_time_rules.express_min_working_days",
            )
        )

    schedule = ScheduleAssessment(
        quote_date=quote_date,
        required_date=request.required_date,
        working_days_available=working_days_available,
        standard_lead_days_required=standard_req,
        express_lead_days_required=express_req,
        minimum_possible_days=express_req,
        urgency_tier=urgency_tier,  # type: ignore[arg-type]
        earliest_standard_date=earliest_standard,
        earliest_express_date=earliest_express,
    )

    # 6. Margin guardrails
    mg = rules.margin_guardrails
    effective_margin = (
        request.margin_pct if request.margin_pct is not None else mg.default_margin_pct
    )
    if effective_margin < mg.min_margin_pct:
        errors.append(
            RuleViolation(
                code="MARGIN_BELOW_MINIMUM",
                field="margin_pct",
                severity="error",
                message=(
                    f"Margin ({effective_margin:.1f}%) is below the floor of "
                    f"{mg.min_margin_pct:.1f}%."
                ),
                rule_reference="rules.margin_guardrails.min_margin_pct",
            )
        )
    elif effective_margin > mg.max_margin_pct:
        errors.append(
            RuleViolation(
                code="MARGIN_ABOVE_MAXIMUM",
                field="margin_pct",
                severity="error",
                message=(
                    f"Margin ({effective_margin:.1f}%) exceeds the configured cap of "
                    f"{mg.max_margin_pct:.1f}%."
                ),
                rule_reference="rules.margin_guardrails.max_margin_pct",
            )
        )
    elif effective_margin < mg.manager_approval_below_pct:
        msg = (
            f"Margin ({effective_margin:.1f}%) is below standard commercial threshold "
            f"({mg.manager_approval_below_pct:.1f}%) and requires Sales Manager approval."
        )
        warnings.append(
            RuleViolation(
                code="MARGIN_REQUIRES_APPROVAL",
                field="margin_pct",
                severity="warning",
                message=msg,
                rule_reference="rules.margin_guardrails.manager_approval_below_pct",
            )
        )
        approval_reasons.append(msg)

    return ValidationResult(
        is_valid=len(errors) == 0,
        errors=tuple(errors),
        warnings=tuple(warnings),
        total_swatches_per_book=total_swatches,
        distinct_materials_count=len(seen_materials),
        total_colour_varieties=total_swatches,
        heavyweight_materials_count=heavyweight_count,
        schedule=schedule,
        effective_margin_pct=effective_margin,
        requires_manager_approval=len(approval_reasons) > 0,
        approval_reasons=tuple(approval_reasons),
    )
