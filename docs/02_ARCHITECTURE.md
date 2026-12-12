# 02 — System Architecture & Scaling to Production
**University of Suffolk × Pike Textiles KTP Technical Assessment**

---

## 1. Core Architectural Principle: Strict Separation of Concerns

The central engineering requirement of this CPQ prototype is **zero coupling** between business rules, costing/pricing data, and user interface presentation. Each concern lives in its own isolated boundary:

| Layer | Files | Responsibility | What It Must NEVER Contain |
|-------|-------|----------------|----------------------------|
| **1. UI Presentation** | `src/pike_cpq/static/` (`index.html`, `styles.css`, `app.js`) | Captures designer inputs, renders live swatch book preview, displays server validation & itemized breakdown, and provides the Sandbox editor. | Zero hardcoded prices, hourly rates, discount percentages, VAT rates, or max-swatch limits. |
| **2. API Orchestration** | `src/pike_cpq/api.py`, `models.py`, `config_loader.py` | Validates HTTP schemas via Pydantic v2, loads immutable configs (applying optional Sandbox overrides), runs Rules Engine first, then Costing Engine. | Zero inline pricing formulas or business-rule conditionals. |
| **3. Business Rules Engine** | `config/rules.json` + `src/pike_cpq/rules_engine.py` | Pure, stateless evaluation of quantity bounds, binding swatch limits, material-binding compatibility, embossing support, working-day lead times, and margin guardrails. | Zero monetary values, unit costs, hourly rates, or shipping fees. |
| **4. Costing & Pricing Engine** | `config/costing_data.json` + `src/pike_cpq/costing_engine.py` | Pure, stateless calculation of materials, volume tiers, complexity factor, worker setup/run time, machine setup/run time, urgency surcharges, margin, weight-based shipping, and VAT. | Zero business-rule validation logic or UI formatting. |

---

## 2. Prototype Architecture Diagram

![Prototype CPQ Architecture](diagrams/architecture.png)

*(Vector source: [architecture.svg](diagrams/architecture.svg))*

### Request Lifecycle (`POST /api/quote`)
1. **UI Layer** posts a JSON `QuoteRequest` (plus optional `rules_override` / `costing_override` from the Sandbox tab) to `POST /api/quote`.
2. **Config Loader** loads `config/rules.json` and `config/costing_data.json` into frozen (immutable) Pydantic v2 models (`RulesConfig`, `CostingConfig`). If Sandbox overrides are provided, `deep_merge()` produces a brand-new immutable config instance without mutating disk files or global state.
3. **Rules Engine** (`evaluate_rules(request, rules_cfg)`) runs first. It produces an immutable `ValidationResult` containing blocking `errors`, advisory `warnings`, `schedule` (`standard` / `express` / `impossible`), and `requires_manager_approval`.
4. **Gatekeeper**: If `validation.is_valid` is `False`, the API immediately returns `costing: null` alongside structured error codes and `rule_reference` pointers.
5. **Costing Engine** (`calculate_costing(request, validation, costing_cfg)`) executes only on valid configurations and returns a penny-accurate `CostBreakdown`.
6. **UI Layer** renders the response directly without performing any secondary pricing calculations.

### Why Pure Functions + Immutability Matter
- **Deterministic Testing:** Every test can pass an explicit `quote_date` and custom config overrides, enabling exact hand-verified penny assertions (`test_hand_verified_reference_calculation`).
- **Zero Side Effects:** Concurrent quote requests (including simultaneous Sandbox experiments) cannot interfere with each other.
- **Seamless Packaging:** `src/pike_cpq/paths.py` transparently resolves `config/` and `static/` in development, cloud serverless (Vercel/Render), and PyInstaller `--onefile` (`sys._MEIPASS`) bundles.

---

## 3. Scaling to Production (Enterprise KTP Roadmap)

While externalized JSON files and stateless Python engines are ideal for an agile KTP prototype, scaling Pike Textiles' CPQ to multi-user commercial production requires enterprise data governance, auditability, and system integration.

![Production Scaling Architecture](diagrams/scaling_architecture.png)

*(Vector source: [scaling_architecture.svg](diagrams/scaling_architecture.svg))*

### Key Production Evolution Pillars

1. **Effective-Dated Rate Cards (PostgreSQL)**
   - Replace flat `costing_data.json` with normalized, versioned PostgreSQL tables (`rate_card_versions`, `material_rates`, `labour_machine_rates`, `shipping_zones`) using `valid_from` / `valid_to` temporal ranges and optimistic concurrency control.
   - Pricing Admins can stage next quarter's wool price increase ahead of time; the engine automatically selects the active rate card for the quote's effective date.

2. **Immutable Quote Snapshots (Audit & Commercial Integrity)**
   - Whenever a quote is issued to a customer, persist an **immutable Quote Snapshot** (`quotes` + `quote_snapshots` JSONB ledger) recording the exact `QuoteRequest`, `rules_version_id`, `rate_card_version_id`, `ValidationResult`, and `CostBreakdown`.
   - Re-opening a 6-month-old quote displays the exact historical prices and assumptions—never silently recalculating against today's rates.

3. **Declarative Rule Engine with Approval Workflow (JSON-Logic / OPA)**
   - Evolve `rules.json` into a versioned declarative policy store evaluated via **JSON-Logic** or **Open Policy Agent (OPA)** so non-developers can author compound rules (e.g., *"IF customer_tier == 'Trade' AND material == 'Velvet' THEN min_margin = 22%"*).
   - Introduce **Maker-Checker Publishing** with automated dry-run impact analysis (replaying the last 100 quotes against a draft rule change before activation).

4. **RBAC & Enterprise Identity (OIDC / Microsoft Entra ID)**
   - Enforce Role-Based Access Control across four roles:
     - **Designer:** Configure quotes, preview books, export customer PDFs.
     - **Sales Manager:** Approve low-margin (`< 25%`) or high-volume (`≥ 500`) quotes.
     - **Production Planner:** Adjust lead-time capacity thresholds and view machine-hour load.
     - **Pricing Admin:** Draft and publish new rate cards and business rules.

5. **ERP & CRM Integration (Transactional Outbox + Event Bus)**
   - **Inbound (ERP → CPQ):** Nightly or webhook-driven sync of raw fabric mill costs and live stock levels from ERP (e.g., Sage 200 / NetSuite / SAP Business One).
   - **Outbound (CPQ → CRM & Workshop):** Approved quotes emit domain events (`QuoteApproved`, `OrderConfirmed`) via a transactional outbox to update HubSpot/Salesforce opportunities and generate workshop job tickets.

6. **Full Audit Trail & Observability**
   - Append-only audit log capturing *who* changed *which* rate/rule, *when*, and *why*.
   - OpenTelemetry traces and structured JSON metrics tracking quote conversion rate, average margin, express-rush frequency, and API p99 latency.
