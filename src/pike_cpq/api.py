"""FastAPI application exposing Pike Textiles CPQ endpoints and static UI."""

from __future__ import annotations

import hashlib
import json
from datetime import date
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import ValidationError

from pike_cpq import __version__
from pike_cpq.config_loader import load_costing_config, load_rules_config
from pike_cpq.costing_engine import calculate_costing
from pike_cpq.models import QuoteRequest, QuoteResponse, RuleViolation
from pike_cpq.paths import get_static_dir
from pike_cpq.rules_engine import evaluate_rules


def _build_quote_id(request: QuoteRequest, quote_date: date) -> str:
    payload = json.dumps(
        {
            "customer": request.customer_name,
            "project": request.project_reference,
            "materials": [m.model_dump() for m in request.materials],
            "qty": request.book_quantity,
            "binding": request.binding_type,
            "size": request.swatch_size,
            "required": request.required_date.isoformat(),
        },
        sort_keys=True,
    )
    digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()[:6].upper()
    return f"PT-{quote_date.strftime('%Y%m%d')}-{digest}"


def create_app() -> FastAPI:
    """Create and configure the FastAPI application instance."""
    app = FastAPI(
        title="Pike Textiles CPQ Digital Decision Support",
        description=(
            "Configure-Price-Quote prototype for bespoke upholstery sample books "
            "with strictly separated Business Rules, Costing Data, and UI."
        ),
        version=__version__,
    )

    @app.get("/api/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "version": __version__}

    @app.get("/api/config")
    def get_config() -> dict[str, Any]:
        rules = load_rules_config()
        costing = load_costing_config()
        return {
            "rules": rules.model_dump(mode="json"),
            "costing_data": costing.model_dump(mode="json"),
        }

    @app.get("/api/meta")
    def get_meta() -> dict[str, Any]:
        rules = load_rules_config()
        costing = load_costing_config()

        materials_list: list[dict[str, Any]] = []
        for mat_id, mat_cost in costing.materials.items():
            mat_rule = rules.material_rules.get(mat_id)
            materials_list.append(
                {
                    "id": mat_id,
                    "name": mat_cost.name,
                    "category": mat_cost.category,
                    "composition": mat_cost.composition,
                    "gsm": mat_cost.gsm,
                    "swatch_unit_cost_gbp": mat_cost.swatch_unit_cost_gbp,
                    "handling_complexity": mat_cost.handling_complexity,
                    "palette_hex": list(mat_cost.palette_hex),
                    "heavyweight": mat_rule.heavyweight if mat_rule else False,
                }
            )

        bindings_list: list[dict[str, Any]] = []
        for bind_id, bind_rule in rules.binding_rules.items():
            bind_cost = costing.bindings.get(bind_id)
            bindings_list.append(
                {
                    "id": bind_id,
                    "label": bind_rule.label,
                    "max_swatches": bind_rule.max_swatches,
                    "allowed_swatch_sizes": list(bind_rule.allowed_swatch_sizes),
                    "disallowed_materials": list(bind_rule.disallowed_materials),
                    "supports_cover_embossing": bind_rule.supports_cover_embossing,
                    "unit_material_cost_gbp": (
                        bind_cost.unit_material_cost_gbp if bind_cost else 0.0
                    ),
                }
            )

        return {
            "version": __version__,
            "rules_schema_version": rules.schema_version,
            "costing_schema_version": costing.schema_version,
            "currency": costing.currency,
            "currency_symbol": costing.currency_symbol,
            "vat_rate_pct": costing.vat_rate_pct,
            "disclaimer": costing.disclaimer,
            "rules_disclaimer": rules.metadata.disclaimer,
            "materials": materials_list,
            "swatch_sizes": [
                {
                    "id": size_id,
                    "label": cfg.label,
                    "area_multiplier": cfg.area_multiplier,
                }
                for size_id, cfg in costing.swatch_sizes.items()
            ],
            "bindings": bindings_list,
            "additional_requirements": [
                {
                    "id": req_id,
                    "label": cfg.label,
                    "setup_cost_gbp": cfg.setup_cost_gbp,
                    "unit_cost_gbp": cfg.unit_cost_gbp,
                    "complexity_weight": cfg.complexity_weight,
                }
                for req_id, cfg in costing.additional_requirements.items()
            ],
            "shipping_zones": [
                {
                    "id": zone_id,
                    "label": cfg.label,
                    "base_fee_gbp": cfg.base_fee_gbp,
                    "per_kg_gbp": cfg.per_kg_gbp,
                    "free_shipping_threshold_gbp": cfg.free_shipping_threshold_gbp,
                }
                for zone_id, cfg in costing.shipping.zones.items()
            ],
            "volume_discount_tiers": [
                tier.model_dump(mode="json") for tier in costing.volume_discount_tiers
            ],
            "book_quantity_rules": rules.book_quantity.model_dump(mode="json"),
            "swatch_limits": rules.swatch_limits.model_dump(mode="json"),
            "margin_guardrails": rules.margin_guardrails.model_dump(mode="json"),
            "lead_time_rules": rules.lead_time_rules.model_dump(mode="json"),
            "suite_presets": {
                k: v.model_dump(mode="json") for k, v in rules.suite_presets.items()
            },
        }

    @app.post("/api/quote", response_model=QuoteResponse)
    def create_quote(request: QuoteRequest) -> QuoteResponse:
        try:
            rules = load_rules_config(override=request.rules_override)
            costing = load_costing_config(override=request.costing_override)
        except ValidationError as exc:
            raise HTTPException(
                status_code=422,
                detail=f"Invalid sandbox configuration override: {exc.errors()}",
            ) from exc

        validation = evaluate_rules(request, rules)

        # Validate shipping zone existence against costing_data.json
        if request.shipping_zone not in costing.shipping.zones:
            zone_error = RuleViolation(
                code="UNKNOWN_SHIPPING_ZONE",
                field="shipping_zone",
                severity="error",
                message=(
                    f"Shipping zone '{request.shipping_zone}' is not configured in "
                    "costing_data.json."
                ),
                rule_reference="costing_data.shipping.zones",
            )
            validation = validation.model_copy(
                update={
                    "is_valid": False,
                    "errors": (*validation.errors, zone_error),
                }
            )

        cost_breakdown = (
            calculate_costing(request, validation, costing)
            if validation.is_valid
            else None
        )

        quote_id = _build_quote_id(request, validation.schedule.quote_date)
        return QuoteResponse(
            quote_id=quote_id,
            customer_name=request.customer_name,
            project_reference=request.project_reference,
            validation=validation,
            costing=cost_breakdown,
            config_versions={
                "rules": rules.schema_version,
                "costing_data": costing.schema_version,
            },
            sandbox_overrides_active=bool(
                request.rules_override or request.costing_override
            ),
        )

    static_dir = get_static_dir()
    if static_dir.exists():
        app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")

        @app.get("/", include_in_schema=False)
        def serve_index() -> FileResponse:
            return FileResponse(static_dir / "index.html")

    return app


app = create_app()
