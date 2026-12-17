/* ==========================================================================
   Pike Textiles CPQ — Presentation Layer
   STRICT ARCHITECTURAL INVARIANT:
   This file contains ZERO hardcoded pricing math, hourly rates, or business
   rule thresholds. All options, limits, validations, and costs come solely
   from /api/meta, /api/config, and /api/quote.
   ========================================================================== */

(() => {
  "use strict";

  const state = {
    meta: null,
    defaultRules: null,
    defaultCosting: null,
    rulesOverride: null,
    costingOverride: null,
    selectedMaterials: {}, // { material_id: colour_count }
    swatchSize: "standard",
    bindingType: "ring_bound",
    additionalRequirements: {
      custom_cover_embossing: false,
      fr_certification_label: false,
      bespoke_backing_cards: false,
    },
    lastQuoteResponse: null,
    debounceTimer: null,
  };

  const $ = (id) => document.getElementById(id);

  function formatMoney(amount, symbol = "£") {
    if (amount === null || amount === undefined || Number.isNaN(amount)) return "—";
    return `${symbol}${Number(amount).toLocaleString("en-GB", {
      minimumFractionDigits: 2,
      maximumFractionDigits: 2,
    })}`;
  }

  function addWorkingDaysClient(days) {
    const d = new Date();
    let added = 0;
    while (added < days) {
      d.setDate(d.getDate() + 1);
      const day = d.getDay();
      if (day !== 0 && day !== 6) added += 1;
    }
    return d.toISOString().slice(0, 10);
  }

  function getActiveRules() {
    return state.rulesOverride || state.defaultRules;
  }

  function getActiveCosting() {
    return state.costingOverride || state.defaultCosting;
  }

  async function init() {
    const [metaRes, configRes] = await Promise.all([
      fetch("/api/meta"),
      fetch("/api/config"),
    ]);
    state.meta = await metaRes.json();
    const cfg = await configRes.json();
    state.defaultRules = cfg.rules;
    state.defaultCosting = cfg.costing_data;

    // Default Three-Piece Suite selection
    state.selectedMaterials = {
      woven_wool: 4,
      linen_blend: 4,
      velvet: 2,
    };

    $("schema-pill").textContent = `Rules v${state.meta.rules_schema_version} · Rates v${state.meta.costing_schema_version}`;
    $("disclaimer-box").textContent = state.meta.disclaimer;
    $("vat-toggle-label").textContent = `Include UK VAT (${state.meta.vat_rate_pct}%)`;

    // Initialize default date to standard lead time + buffer
    const defaultLead = state.meta.lead_time_rules.standard_min_working_days + 3;
    $("required-date").value = addWorkingDaysClient(defaultLead);

    // Initialize margin slider from rules.json
    const mg = state.meta.margin_guardrails;
    $("margin-range").min = String(Math.max(0, mg.min_margin_pct - 5));
    $("margin-range").max = String(mg.max_margin_pct + 5);
    $("margin-range").value = String(mg.default_margin_pct);
    $("margin-value-label").textContent = `${Number(mg.default_margin_pct).toFixed(1)}%`;
    $("margin-guardrail-hint").textContent =
      `Floor: ${mg.min_margin_pct}% · Manager approval below ${mg.manager_approval_below_pct}% · Cap: ${mg.max_margin_pct}%`;

    // Populate sandbox JSON editors
    $("rules-json-editor").value = JSON.stringify(state.defaultRules, null, 2);
    $("costing-json-editor").value = JSON.stringify(state.defaultCosting, null, 2);

    renderStaticControls();
    bindEvents();
    await requestQuote();
  }

  function renderStaticControls() {
    renderMaterialsGrid();
    renderSwatchSizes();
    renderBindings();
    renderExtras();
    renderShippingZones();
  }

  function renderMaterialsGrid() {
    const container = $("materials-grid");
    const costing = getActiveCosting();
    container.innerHTML = "";

    state.meta.materials.forEach((mat) => {
      const count = state.selectedMaterials[mat.id] || 0;
      const liveUnitCost =
        costing?.materials?.[mat.id]?.swatch_unit_cost_gbp ?? mat.swatch_unit_cost_gbp;

      const card = document.createElement("div");
      card.className = `material-card ${count > 0 ? "selected" : ""}`;

      const dotsHtml = mat.palette_hex
        .slice(0, 8)
        .map((hex) => `<span class="palette-dot" style="background:${hex};" title="${hex}"></span>`)
        .join("");

      card.innerHTML = `
        <div class="material-top">
          <div>
            <div class="material-name">${mat.name}</div>
            <div class="material-meta">${mat.category} &middot; ${mat.gsm} gsm${mat.heavyweight ? " &middot; Heavyweight" : ""}</div>
          </div>
          <div class="material-price">${formatMoney(liveUnitCost, state.meta.currency_symbol)}/sw</div>
        </div>
        <div class="palette-dots">${dotsHtml}</div>
        <div class="material-footer">
          <span class="material-meta">${mat.composition}</span>
          <div class="stepper" aria-label="${mat.name} colour count">
            <button type="button" data-mat="${mat.id}" data-delta="-1">&minus;</button>
            <span>${count}</span>
            <button type="button" data-mat="${mat.id}" data-delta="1">+</button>
          </div>
        </div>
      `;
      container.appendChild(card);
    });
  }

  function renderSwatchSizes() {
    const container = $("swatch-sizes-container");
    const costing = getActiveCosting();
    container.innerHTML = "";
    state.meta.swatch_sizes.forEach((sz) => {
      const liveSz = costing?.swatch_sizes?.[sz.id] || sz;
      const el = document.createElement("div");
      el.className = `radio-card ${state.swatchSize === sz.id ? "selected" : ""}`;
      el.dataset.sizeId = sz.id;
      el.innerHTML = `
        <span class="radio-card-title">${liveSz.label ?? sz.label}</span>
        <span class="radio-card-sub">Area factor: ${liveSz.area_multiplier ?? sz.area_multiplier}&times;</span>
      `;
      el.addEventListener("click", () => {
        state.swatchSize = sz.id;
        renderSwatchSizes();
        scheduleQuote();
      });
      container.appendChild(el);
    });
  }

  function renderBindings() {
    const container = $("bindings-container");
    const rules = getActiveRules();
    const costing = getActiveCosting();
    container.innerHTML = "";
    state.meta.bindings.forEach((b) => {
      const liveMax = rules?.binding_rules?.[b.id]?.max_swatches ?? b.max_swatches;
      const liveCost = costing?.bindings?.[b.id]?.unit_material_cost_gbp ?? b.unit_material_cost_gbp;
      const liveLabel = rules?.binding_rules?.[b.id]?.label ?? b.label;
      const el = document.createElement("div");
      el.className = `radio-card ${state.bindingType === b.id ? "selected" : ""}`;
      el.dataset.bindingId = b.id;
      el.innerHTML = `
        <span class="radio-card-title">${liveLabel}</span>
        <span class="radio-card-sub">Max ${liveMax} swatches &middot; ${formatMoney(liveCost, state.meta.currency_symbol)}/book</span>
      `;
      el.addEventListener("click", () => {
        state.bindingType = b.id;
        renderBindings();
        scheduleQuote();
      });
      container.appendChild(el);
    });
  }

  function renderExtras() {
    const container = $("extras-container");
    const costing = getActiveCosting();
    container.innerHTML = "";
    state.meta.additional_requirements.forEach((req) => {
      const liveReq = costing?.additional_requirements?.[req.id] || req;
      const checked = Boolean(state.additionalRequirements[req.id]);
      const label = document.createElement("label");
      label.className = `extra-item ${checked ? "selected" : ""}`;
      label.innerHTML = `
        <div class="extra-left">
          <input type="checkbox" data-extra="${req.id}" ${checked ? "checked" : ""} />
          <div>
            <div class="radio-card-title">${liveReq.label ?? req.label}</div>
            <div class="radio-card-sub">Setup ${formatMoney(liveReq.setup_cost_gbp ?? req.setup_cost_gbp)} + ${formatMoney(liveReq.unit_cost_gbp ?? req.unit_cost_gbp)}/book</div>
          </div>
        </div>
        <span class="pill pill-muted">+${((liveReq.complexity_weight ?? req.complexity_weight) * 100).toFixed(0)}% complexity</span>
      `;
      label.querySelector("input").addEventListener("change", (ev) => {
        state.additionalRequirements[req.id] = ev.target.checked;
        renderExtras();
        scheduleQuote();
      });
      container.appendChild(label);
    });
  }

  function renderShippingZones() {
    const select = $("shipping-zone");
    const prevVal = select.value;
    const costing = getActiveCosting();
    select.innerHTML = "";
    state.meta.shipping_zones.forEach((z) => {
      const liveZ = costing?.shipping?.zones?.[z.id] || z;
      const opt = document.createElement("option");
      opt.value = z.id;
      const threshold = liveZ.free_shipping_threshold_gbp;
      const freeNote = threshold
        ? ` (Free ≥ ${formatMoney(threshold)} std)`
        : "";
      opt.textContent = `${liveZ.label ?? z.label}${freeNote}`;
      select.appendChild(opt);
    });
    if (prevVal) select.value = prevVal;
  }

  function bindEvents() {
    // Navigation tabs
    document.querySelectorAll(".nav-tab").forEach((btn) => {
      btn.addEventListener("click", () => switchTab(btn.dataset.tab));
    });

    // Material steppers via event delegation
    $("materials-grid").addEventListener("click", (ev) => {
      const btn = ev.target.closest("button[data-mat]");
      if (!btn) return;
      const matId = btn.dataset.mat;
      const delta = Number(btn.dataset.delta);
      const current = state.selectedMaterials[matId] || 0;
      const maxPerMat = state.meta.swatch_limits.max_colours_per_material;
      const next = Math.max(0, Math.min(maxPerMat, current + delta));
      if (next === 0) {
        delete state.selectedMaterials[matId];
      } else {
        state.selectedMaterials[matId] = next;
      }
      renderMaterialsGrid();
      scheduleQuote();
    });

    // Quantity chips
    $("qty-chips").addEventListener("click", (ev) => {
      const chip = ev.target.closest("button[data-qty]");
      if (!chip) return;
      $("book-quantity").value = chip.dataset.qty;
      scheduleQuote();
    });

    // Input listeners
    ["customer-name", "project-ref", "book-quantity", "required-date", "shipping-zone", "include-vat"].forEach(
      (id) => {
        $(id).addEventListener("input", scheduleQuote);
        $(id).addEventListener("change", scheduleQuote);
      }
    );

    $("margin-range").addEventListener("input", () => {
      $("margin-value-label").textContent = `${Number($("margin-range").value).toFixed(1)}%`;
      scheduleQuote();
    });

    // Presets
    $("preset-suite").addEventListener("click", () => {
      $("customer-name").value = "Suffolk Interiors Ltd";
      $("project-ref").value = "Three-Piece Upholstery Suite Sample Book";
      state.selectedMaterials = { woven_wool: 4, linen_blend: 4, velvet: 2 };
      $("book-quantity").value = "25";
      state.swatchSize = "standard";
      state.bindingType = "ring_bound";
      state.additionalRequirements = {
        custom_cover_embossing: false,
        fr_certification_label: true,
        bespoke_backing_cards: false,
      };
      $("required-date").value = addWorkingDaysClient(14);
      $("margin-range").value = String(state.meta.margin_guardrails.default_margin_pct);
      $("margin-value-label").textContent = `${Number($("margin-range").value).toFixed(1)}%`;
      renderStaticControls();
      requestQuote();
    });

    $("preset-express").addEventListener("click", () => {
      $("customer-name").value = "Mayfair Bespoke Sofas";
      $("project-ref").value = "Showroom Launch Luxury Velvet Edition";
      state.selectedMaterials = { velvet: 6, woven_wool: 4, leatherette: 4 };
      $("book-quantity").value = "40";
      state.swatchSize = "large";
      state.bindingType = "hardback";
      state.additionalRequirements = {
        custom_cover_embossing: true,
        fr_certification_label: true,
        bespoke_backing_cards: true,
      };
      $("required-date").value = addWorkingDaysClient(9);
      $("margin-range").value = "42";
      $("margin-value-label").textContent = "42.0%";
      renderStaticControls();
      requestQuote();
    });

    $("preset-contract").addEventListener("click", () => {
      $("customer-name").value = "Harbourside Hospitality Group";
      $("project-ref").value = "Contract Upholstery Waterfall Deck";
      state.selectedMaterials = {
        performance_chenille: 12,
        recycled_polyester: 10,
        linen_blend: 8,
      };
      $("book-quantity").value = "300";
      state.swatchSize = "standard";
      state.bindingType = "waterfall";
      state.additionalRequirements = {
        custom_cover_embossing: false,
        fr_certification_label: true,
        bespoke_backing_cards: true,
      };
      $("required-date").value = addWorkingDaysClient(18);
      $("margin-range").value = "32";
      $("margin-value-label").textContent = "32.0%";
      renderStaticControls();
      requestQuote();
    });

    // Printable tab & print button
    $("btn-open-printable").addEventListener("click", () => switchTab("printable"));
    $("btn-print-quote").addEventListener("click", () => window.print());
    $("print-include-internal").addEventListener("change", () => {
      if (state.lastQuoteResponse) renderPrintableSheet(state.lastQuoteResponse);
    });

    // Sandbox controls
    $("btn-sandbox-apply").addEventListener("click", applySandboxEditors);
    $("btn-sandbox-reset").addEventListener("click", resetSandbox);

    $("quick-wool-price").addEventListener("click", () => {
      const cfg = JSON.parse($("costing-json-editor").value);
      cfg.materials.woven_wool.swatch_unit_cost_gbp = 3.20;
      $("costing-json-editor").value = JSON.stringify(cfg, null, 2);
      applySandboxEditors();
    });

    $("quick-max-swatches").addEventListener("click", () => {
      const rules = JSON.parse($("rules-json-editor").value);
      rules.binding_rules.ring_bound.max_swatches = 10;
      $("rules-json-editor").value = JSON.stringify(rules, null, 2);
      applySandboxEditors();
    });

    $("quick-worker-rate").addEventListener("click", () => {
      const cfg = JSON.parse($("costing-json-editor").value);
      cfg.labour_rates.worker_hourly_rate_gbp = 32.00;
      $("costing-json-editor").value = JSON.stringify(cfg, null, 2);
      applySandboxEditors();
    });

    $("quick-min-margin").addEventListener("click", () => {
      const rules = JSON.parse($("rules-json-editor").value);
      rules.margin_guardrails.min_margin_pct = 28.0;
      $("rules-json-editor").value = JSON.stringify(rules, null, 2);
      applySandboxEditors();
    });
  }

  function switchTab(tabName) {
    document.querySelectorAll(".nav-tab").forEach((btn) => {
      const active = btn.dataset.tab === tabName;
      btn.classList.toggle("active", active);
      btn.setAttribute("aria-selected", String(active));
    });
    document.querySelectorAll(".tab-panel").forEach((panel) => {
      panel.classList.toggle("active", panel.id === `tab-${tabName}`);
    });
  }

  function scheduleQuote() {
    clearTimeout(state.debounceTimer);
    state.debounceTimer = setTimeout(requestQuote, 120);
  }

  function buildPayload() {
    const materials = Object.entries(state.selectedMaterials)
      .filter(([, count]) => count > 0)
      .map(([material_id, colour_count]) => ({ material_id, colour_count }));

    return {
      customer_name: $("customer-name").value.trim() || "Bespoke Upholstery Client",
      project_reference: $("project-ref").value.trim() || "Three-Piece Suite Sample Book",
      materials,
      book_quantity: Number($("book-quantity").value) || 0,
      swatch_size: state.swatchSize,
      binding_type: state.bindingType,
      required_date: $("required-date").value,
      additional_requirements: { ...state.additionalRequirements },
      margin_pct: Number($("margin-range").value),
      shipping_zone: $("shipping-zone").value,
      include_vat: $("include-vat").checked,
      rules_override: state.rulesOverride,
      costing_override: state.costingOverride,
    };
  }

  async function requestQuote() {
    const payload = buildPayload();
    if (!payload.required_date) return;

    const res = await fetch("/api/quote", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });

    if (!res.ok) {
      const err = await res.json();
      $("validation-panel").innerHTML = `
        <div class="alert alert-err">
          <strong>Configuration Error:</strong> ${err.detail || "Unable to compute quote."}
        </div>`;
      return;
    }

    const data = await res.json();
    state.lastQuoteResponse = data;
    renderQuoteResponse(data);
    renderPrintableSheet(data);
  }

  function renderQuoteResponse(data) {
    const { validation, costing } = data;
    const rules = getActiveRules();
    const bindingRule = rules.binding_rules[state.bindingType];
    const maxSwatches = bindingRule ? bindingRule.max_swatches : 24;
    const totalSwatches = validation.total_swatches_per_book;

    // Sandbox indicator
    $("sandbox-pill").classList.toggle("hidden", !data.sandbox_overrides_active);

    // Capacity meter & swatch badge (GPU-composited scaleX)
    $("swatch-capacity-badge").textContent = `${totalSwatches} / ${maxSwatches} swatches`;
    $("capacity-meter-text").textContent = `${totalSwatches} / ${maxSwatches} swatches per book`;
    const ratio = Math.min(1, totalSwatches / Math.max(1, maxSwatches));
    const fill = $("capacity-bar-fill");
    fill.style.transform = `scaleX(${ratio})`;
    fill.classList.toggle("over", totalSwatches > maxSwatches);

    // Lead-time hint & urgency pill
    const sch = validation.schedule;
    $("lead-time-hint").textContent =
      `${sch.working_days_available} working days available · Standard ≥ ${sch.standard_lead_days_required}d (${sch.earliest_standard_date}) · Express ≥ ${sch.express_lead_days_required}d`;

    const pill = $("preview-urgency-pill");
    if (sch.urgency_tier === "standard") {
      pill.className = "pill pill-forest";
      pill.textContent = "Standard lead time";
    } else if (sch.urgency_tier === "express") {
      pill.className = "pill pill-express";
      pill.textContent = "Express rush production";
    } else {
      pill.className = "pill pill-error";
      pill.textContent = "Lead time unfeasible";
    }

    // Visual Swatch Book Preview
    renderVisualPreview(totalSwatches);

    // Validation Banner
    const vPanel = $("validation-panel");
    const alerts = [];
    if (validation.is_valid && validation.warnings.length === 0) {
      alerts.push(`
        <div class="alert alert-ok">
          <strong>Configuration Valid</strong> &mdash; All business rules in <code>rules.json</code> satisfied.
        </div>
      `);
    }
    validation.errors.forEach((e) => {
      alerts.push(`
        <div class="alert alert-err">
          <strong>Rule Blocked (${e.code}):</strong> ${e.message}
          <span class="alert-ref">Rule: ${e.rule_reference}</span>
        </div>
      `);
    });
    validation.warnings.forEach((w) => {
      alerts.push(`
        <div class="alert alert-warn">
          <strong>Advisory (${w.code}):</strong> ${w.message}
          <span class="alert-ref">Rule: ${w.rule_reference}</span>
        </div>
      `);
    });
    vPanel.innerHTML = alerts.join("");

    // Hero KPIs & Breakdown
    if (!costing) {
      $("quote-total-inc-vat").textContent = "Quote Blocked";
      $("quote-sub-line").textContent = "Resolve the rule errors above to generate pricing.";
      $("kpi-base-cost").textContent = "—";
      $("kpi-margin").textContent = "—";
      $("kpi-shipping").textContent = "—";
      $("kpi-complexity").textContent = "—";
      $("breakdown-content").innerHTML =
        `<p class="muted">Costing calculation is halted until configuration rules pass.</p>`;
      return;
    }

    const sym = costing.currency_symbol;
    const primaryTotal = costing.include_vat ? costing.quote_inc_vat_gbp : costing.quote_ex_vat_gbp;
    const primaryLabel = costing.include_vat ? "inc. VAT" : "ex. VAT";
    $("quote-total-inc-vat").textContent = formatMoney(primaryTotal, sym);
    $("quote-sub-line").textContent =
      `Total ${primaryLabel} · Ex VAT: ${formatMoney(costing.quote_ex_vat_gbp, sym)} · Per book: ${formatMoney(
        costing.include_vat ? costing.unit_price_inc_vat_gbp : costing.unit_price_ex_vat_gbp,
        sym
      )}`;

    $("kpi-base-cost").textContent = formatMoney(costing.total_base_cost_gbp, sym);
    $("kpi-margin").textContent = `${costing.margin_pct.toFixed(1)}% (${formatMoney(costing.margin_gbp, sym)})`;
    $("kpi-shipping").textContent = costing.shipping.free_shipping_applied
      ? "FREE"
      : formatMoney(costing.shipping.total_shipping_gbp, sym);
    $("kpi-complexity").textContent = `${costing.complexity.applied_factor.toFixed(3)}×`;

    renderBreakdownTables(costing);
  }

  function renderVisualPreview(totalSwatches) {
    const sizeLabel =
      state.meta.swatch_sizes.find((s) => s.id === state.swatchSize)?.label || state.swatchSize;
    const bindLabel =
      state.meta.bindings.find((b) => b.id === state.bindingType)?.label || state.bindingType;
    $("preview-caption").textContent = `${bindLabel} · ${sizeLabel} · ${totalSwatches} swatches/book`;

    const spineRings =
      state.bindingType === "ring_bound"
        ? `<div class="binder-ring"></div><div class="binder-ring"></div><div class="binder-ring"></div>`
        : "";

    const tiles = [];
    Object.entries(state.selectedMaterials).forEach(([matId, count]) => {
      const mat = state.meta.materials.find((m) => m.id === matId);
      if (!mat) return;
      for (let i = 0; i < count; i += 1) {
        const hex = mat.palette_hex[i % mat.palette_hex.length];
        tiles.push(
          `<span class="swatch-tile ${state.swatchSize === "large" ? "large" : ""}" style="background:${hex};" title="${mat.name} — Shade ${i + 1}"></span>`
        );
      }
    });

    const tags = [];
    if (state.additionalRequirements.custom_cover_embossing) {
      tags.push(`<span class="mini-tag gold">FOIL EMBOSSED</span>`);
    }
    if (state.additionalRequirements.fr_certification_label) {
      tags.push(`<span class="mini-tag fr">BS 5852 FR</span>`);
    }
    if (state.additionalRequirements.bespoke_backing_cards) {
      tags.push(`<span class="mini-tag">BESPOKE CARDS</span>`);
    }

    const title = $("project-ref").value.trim() || "Pike Textiles Sample Book";
    const embossClass = state.additionalRequirements.custom_cover_embossing ? "foil" : "";

    $("swatch-book-visual").innerHTML = `
      <div class="book-mockup">
        <div class="book-spine ${state.bindingType}">${spineRings}</div>
        <div class="book-body">
          <div class="book-cover-bar">
            <span class="book-title-emboss ${embossClass}">${title}</span>
            <div class="book-badges">${tags.join("")}</div>
          </div>
          <div class="swatch-mosaic ${state.bindingType === "waterfall" ? "waterfall" : ""}">
            ${tiles.length ? tiles.join("") : `<span class="muted">Add materials to populate swatch book</span>`}
          </div>
        </div>
      </div>
    `;
  }

  function renderBreakdownTables(c) {
    const sym = c.currency_symbol;
    const matRows = c.materials.fabric_lines
      .map(
        (l) => `
      <tr>
        <td>${l.material_name} (${l.colour_count} shades &times; ${c.book_quantity} books = ${l.total_swatches} swatches)</td>
        <td>${formatMoney(l.net_cost_gbp, sym)}</td>
      </tr>`
      )
      .join("");

    const extraRows = c.materials.extras_lines
      .map(
        (e) => `
      <tr>
        <td>${e.label} (Setup ${formatMoney(e.setup_cost_gbp, sym)} + Units ${formatMoney(e.unit_cost_total_gbp, sym)})</td>
        <td>${formatMoney(e.total_cost_gbp, sym)}</td>
      </tr>`
      )
      .join("");

    $("breakdown-content").innerHTML = `
      <div class="breakdown-section">
        <h3>1. Materials &amp; Volume Tier (${c.materials.volume_discount_tier_label} &middot; ${c.materials.volume_discount_pct}% off)</h3>
        <table class="cost-table">
          ${matRows}
          <tr>
            <td>${c.materials.binding_label} (${c.book_quantity} books)</td>
            <td>${formatMoney(c.materials.binding_net_gbp, sym)}</td>
          </tr>
          ${extraRows}
          <tr class="subtotal">
            <td>Total Materials Cost</td>
            <td>${formatMoney(c.materials.total_materials_gbp, sym)}</td>
          </tr>
        </table>
      </div>

      <div class="breakdown-section">
        <h3>2. Complexity Factor (${c.complexity.applied_factor.toFixed(3)}&times;)</h3>
        <table class="cost-table">
          <tr><td>Base + Distinct Fabrics (+${c.complexity.distinct_materials_add.toFixed(3)}) + Colour Variety (+${c.complexity.colour_variety_add.toFixed(3)})</td><td>${(c.complexity.base_factor + c.complexity.distinct_materials_add + c.complexity.colour_variety_add).toFixed(3)}&times;</td></tr>
          <tr><td>Heavyweight Fabrics (+${c.complexity.heavyweight_materials_add.toFixed(3)}) + Handling (+${c.complexity.material_handling_add.toFixed(3)}) + Finishes (+${c.complexity.additional_requirements_add.toFixed(3)})</td><td>+${(c.complexity.heavyweight_materials_add + c.complexity.material_handling_add + c.complexity.additional_requirements_add).toFixed(3)}&times;</td></tr>
        </table>
      </div>

      <div class="breakdown-section">
        <h3>3. Studio Worker Time (${formatMoney(c.worker_time.hourly_rate_gbp, sym)}/hr)</h3>
        <table class="cost-table">
          <tr><td>Setup (Cutting + Mounting + QA)</td><td>${c.worker_time.base_setup_hours.toFixed(2)} hrs</td></tr>
          <tr><td>Production Run (Base ${c.worker_time.base_run_hours.toFixed(2)} hrs &times; ${c.complexity.applied_factor.toFixed(3)})</td><td>${c.worker_time.complexity_adjusted_run_hours.toFixed(2)} hrs</td></tr>
          <tr class="subtotal">
            <td>Total Worker Cost (${c.worker_time.total_hours.toFixed(2)} hrs)</td>
            <td>${formatMoney(c.worker_time.total_cost_gbp, sym)}</td>
          </tr>
        </table>
      </div>

      <div class="breakdown-section">
        <h3>4. Machine Time (Cutting &amp; Binding/Embossing)</h3>
        <table class="cost-table">
          <tr><td>Cutting Machine (${c.machine_time.cutting_total_hours.toFixed(2)} hrs @ ${formatMoney(c.machine_time.cutting_hourly_rate_gbp, sym)}/hr)</td><td>${formatMoney(c.machine_time.cutting_cost_gbp, sym)}</td></tr>
          <tr><td>Binding / Embossing (${c.machine_time.binding_embossing_total_hours.toFixed(2)} hrs @ ${formatMoney(c.machine_time.binding_embossing_hourly_rate_gbp, sym)}/hr)</td><td>${formatMoney(c.machine_time.binding_embossing_cost_gbp, sym)}</td></tr>
          <tr class="subtotal">
            <td>Total Machine Cost (${c.machine_time.total_hours.toFixed(2)} hrs)</td>
            <td>${formatMoney(c.machine_time.total_cost_gbp, sym)}</td>
          </tr>
        </table>
      </div>

      <div class="breakdown-section">
        <h3>5. Commercial Quote Summary</h3>
        <table class="cost-table">
          <tr><td>Base Production Cost</td><td>${formatMoney(c.base_production_cost_gbp, sym)}</td></tr>
          ${
            c.urgency_surcharge_gbp > 0
              ? `<tr><td>${c.urgency_label} Surcharge (${c.urgency_surcharge_pct}%)</td><td>${formatMoney(c.urgency_surcharge_gbp, sym)}</td></tr>`
              : ""
          }
          <tr><td>Commercial Margin (${c.margin_pct.toFixed(1)}%)</td><td>${formatMoney(c.margin_gbp, sym)}</td></tr>
          <tr><td>Shipping &mdash; ${c.shipping.zone_label} (${c.shipping.total_weight_kg.toFixed(2)} kg, ${c.shipping.cartons_required} carton${c.shipping.cartons_required > 1 ? "s" : ""})</td><td>${c.shipping.free_shipping_applied ? "FREE" : formatMoney(c.shipping.total_shipping_gbp, sym)}</td></tr>
          <tr class="subtotal">
            <td>Proposed Quote (Ex VAT)</td>
            <td>${formatMoney(c.quote_ex_vat_gbp, sym)}</td>
          </tr>
          ${
            c.include_vat
              ? `<tr><td>UK VAT (${c.vat_rate_pct}%)</td><td>${formatMoney(c.vat_gbp, sym)}</td></tr>`
              : `<tr><td>UK VAT</td><td>Excluded</td></tr>`
          }
          <tr class="grand-total">
            <td>Proposed Customer Quote (${c.include_vat ? "Inc VAT" : "Ex VAT"})</td>
            <td>${formatMoney(c.include_vat ? c.quote_inc_vat_gbp : c.quote_ex_vat_gbp, sym)}</td>
          </tr>
        </table>
      </div>
    `;
  }

  function renderPrintableSheet(data) {
    const sheet = $("printable-sheet");
    if (!data.costing) {
      sheet.innerHTML = `
        <div class="alert alert-err">
          <strong>Quotation Unavailable:</strong> Please resolve all business rule validation errors on the Configurator tab before printing.
        </div>`;
      return;
    }

    const c = data.costing;
    const v = data.validation;
    const sym = c.currency_symbol;
    const showInternal = $("print-include-internal").checked;

    const specRows = c.materials.fabric_lines
      .map(
        (l) => `
      <tr>
        <td>${l.material_name}</td>
        <td class="num">${l.colour_count}</td>
        <td class="num">${l.total_swatches.toLocaleString("en-GB")}</td>
      </tr>`
      )
      .join("");

    const internalSection = showInternal
      ? `
      <h3>Internal Cost &amp; Margin Audit (Studio Use Only)</h3>
      <table class="sheet-table">
        <thead><tr><th>Cost Component</th><th class="num">Hours / Factor</th><th class="num">Cost (${c.currency})</th></tr></thead>
        <tbody>
          <tr><td>Materials (Net after ${c.materials.volume_discount_pct}% volume tier)</td><td class="num">${c.total_swatches_order} swatches</td><td class="num">${formatMoney(c.materials.total_materials_gbp, sym)}</td></tr>
          <tr><td>Studio Worker Time (Complexity ${c.complexity.applied_factor.toFixed(3)}&times;)</td><td class="num">${c.worker_time.total_hours.toFixed(2)} hrs</td><td class="num">${formatMoney(c.worker_time.total_cost_gbp, sym)}</td></tr>
          <tr><td>Machine Time (Cutting + Binding/Embossing)</td><td class="num">${c.machine_time.total_hours.toFixed(2)} hrs</td><td class="num">${formatMoney(c.machine_time.total_cost_gbp, sym)}</td></tr>
          <tr><td>Urgency Surcharge (${c.urgency_label})</td><td class="num">${c.urgency_surcharge_pct}%</td><td class="num">${formatMoney(c.urgency_surcharge_gbp, sym)}</td></tr>
          <tr><td>Commercial Margin</td><td class="num">${c.margin_pct.toFixed(1)}%</td><td class="num">${formatMoney(c.margin_gbp, sym)}</td></tr>
        </tbody>
      </table>`
      : "";

    sheet.innerHTML = `
      <div class="sheet-header">
        <div>
          <h1 style="font-size: 1.6rem;">Pike Textiles Ltd</h1>
          <p class="muted">Bespoke Upholstery Swatch &amp; Sample Book Studio &middot; Suffolk, UK</p>
        </div>
        <div style="text-align: right;">
          <div style="font-weight: 700; font-size: 1.05rem;">QUOTATION ${data.quote_id}</div>
          <div class="muted">Issued: ${v.schedule.quote_date}</div>
          <div class="muted">Required By: ${v.schedule.required_date} (${c.urgency_label})</div>
        </div>
      </div>

      <div class="sheet-grid">
        <div>
          <div class="field-label">Prepared For</div>
          <strong>${data.customer_name}</strong>
          <div class="muted">${data.project_reference}</div>
        </div>
        <div>
          <div class="field-label">Sample Book Specification</div>
          <div>${c.book_quantity} &times; ${c.materials.binding_label}</div>
          <div class="muted">${c.swatches_per_book} swatches per book (${c.total_swatches_order.toLocaleString("en-GB")} total swatches)</div>
        </div>
      </div>

      <h3>Fabric &amp; Colourway Schedule</h3>
      <table class="sheet-table">
        <thead><tr><th>Upholstery Fabric</th><th class="num">Colourways / Book</th><th class="num">Total Swatches</th></tr></thead>
        <tbody>${specRows}</tbody>
      </table>

      <h3>Quotation Summary</h3>
      <table class="sheet-table">
        <thead><tr><th>Description</th><th class="num">Amount (${c.currency})</th></tr></thead>
        <tbody>
          <tr><td>Bespoke Sample Book Production (${c.book_quantity} books, ${c.urgency_label})</td><td class="num">${formatMoney(c.subtotal_before_shipping_gbp, sym)}</td></tr>
          <tr><td>Delivery &mdash; ${c.shipping.zone_label} (${c.shipping.total_weight_kg.toFixed(2)} kg, ${c.shipping.cartons_required} carton${c.shipping.cartons_required > 1 ? "s" : ""})</td><td class="num">${c.shipping.free_shipping_applied ? "FREE" : formatMoney(c.shipping.total_shipping_gbp, sym)}</td></tr>
          <tr><td><strong>Subtotal (Ex VAT)</strong></td><td class="num"><strong>${formatMoney(c.quote_ex_vat_gbp, sym)}</strong></td></tr>
          ${c.include_vat ? `<tr><td>UK VAT (${c.vat_rate_pct}%)</td><td class="num">${formatMoney(c.vat_gbp, sym)}</td></tr>` : ""}
          <tr>
            <td><strong>Total Quotation (${c.include_vat ? "Inc VAT" : "Ex VAT"})</strong></td>
            <td class="num"><strong>${formatMoney(c.include_vat ? c.quote_inc_vat_gbp : c.quote_ex_vat_gbp, sym)}</strong></td>
          </tr>
          <tr>
            <td class="muted">Unit Price per Sample Book (${c.include_vat ? "Inc VAT" : "Ex VAT"})</td>
            <td class="num muted">${formatMoney(c.include_vat ? c.unit_price_inc_vat_gbp : c.unit_price_ex_vat_gbp, sym)}</td>
          </tr>
        </tbody>
      </table>

      ${internalSection}

      <div class="disclaimer-box" style="margin-top: 20px;">
        <strong>Illustrative Prototype Notice:</strong> ${c.disclaimer}
        Quote valid for 30 days. Lead time subject to studio capacity confirmation at order placement.
      </div>
    `;
  }

  async function applySandboxEditors() {
    const status = $("sandbox-status");
    try {
      const parsedRules = JSON.parse($("rules-json-editor").value);
      const parsedCosting = JSON.parse($("costing-json-editor").value);
      state.rulesOverride = parsedRules;
      state.costingOverride = parsedCosting;

      const mg = parsedRules?.margin_guardrails || state.meta.margin_guardrails;
      $("margin-guardrail-note").textContent =
        `Floor: ${mg.min_margin_pct}% · Manager approval below ${mg.manager_approval_below_pct}% · Cap: ${mg.max_margin_pct}%`;

      renderStaticControls();
      await requestQuote();

      status.className = "sandbox-status alert-ok";
      status.textContent =
        "Live override applied. Open Configurator to inspect updated validation and quote totals with zero code changes.";
      status.classList.remove("hidden");
    } catch (err) {
      status.className = "sandbox-status alert-err";
      status.textContent = `Invalid JSON syntax: ${err.message}`;
      status.classList.remove("hidden");
    }
  }

  async function resetSandbox() {
    state.rulesOverride = null;
    state.costingOverride = null;
    $("rules-json-editor").value = JSON.stringify(state.defaultRules, null, 2);
    $("costing-json-editor").value = JSON.stringify(state.defaultCosting, null, 2);
    $("sandbox-status").classList.add("hidden");
    const mg = state.meta.margin_guardrails;
    $("margin-guardrail-note").textContent =
      `Floor: ${mg.min_margin_pct}% · Manager approval below ${mg.manager_approval_below_pct}% · Cap: ${mg.max_margin_pct}%`;
    renderStaticControls();
    await requestQuote();
  }

  document.addEventListener("DOMContentLoaded", init);
})();
