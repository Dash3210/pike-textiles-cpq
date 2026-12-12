# 01 — Requirements Specification
**University of Suffolk × Pike Textiles KTP Technical Assessment**  
**System:** Upholstery Sample Book Configure-Price-Quote (CPQ) Digital Decision Support Prototype  
**Version:** 1.0.0

> **Illustrative Data Notice:** All material unit costs, worker and machine hourly rates, setup times, shipping bands, and lead-time thresholds referenced in this document and the prototype are realistic illustrative estimates created for KTP assessment purposes. They are externalized in `config/costing_data.json` and `config/rules.json` so Pike Textiles can substitute live commercial figures without code changes.

---

## 1. Business Context & Problem Statement

A furniture manufacturer or interior design customer approaches **Pike Textiles** to quote for a bespoke set of upholstery swatches assembled into a **sample book for a three-piece suite of furniture** (typically a three-seat sofa plus two matching armchairs).

Currently, quoting bespoke sample books manually across spreadsheets introduces three operational risks:
1. **Inconsistent Pricing & Margin Erosion:** Designers may apply outdated fabric costs, omit setup times, or underestimate handling complexity on heavyweight or multi-colourway orders.
2. **Unfeasible Specifications:** Invalid material-to-binding combinations (e.g., rigid leatherette mounted in a waterfall hanger card) or unrealistic delivery dates reach the production floor before being caught.
3. **High Maintenance Overhead:** Embedding pricing constants or production constraints inside application code forces developer intervention whenever raw textile prices, hourly rates, or binding limits change.

This CPQ Digital Decision Support prototype resolves all three risks through **strict architectural separation** of Business Rules (`config/rules.json`), Costing Data (`config/costing_data.json`), and the UI Presentation Layer (`src/pike_cpq/static/`).

---

## 2. User Stories

| ID | Persona | User Story | Key Acceptance Criteria |
|----|---------|------------|-------------------------|
| **US-01** | Textile Designer | As a Pike Textiles designer, I want to select upholstery fabrics and specify colour counts for a three-piece suite sample book so I can rapidly configure a customer's brief. | Designer can select 1–6 fabrics, adjust colourways per fabric, and see a live visual swatch book preview update immediately. |
| **US-02** | Textile Designer | As a designer, I want immediate validation feedback if I exceed swatch capacity, choose an incompatible binding/finish, or enter an unfeasible required date so I never issue an impossible quote. | Blocking errors from `rules.json` halt quote generation and display the exact `rule_reference` and remedial guidance. |
| **US-03** | Textile Designer | As a designer, I want to see a transparent itemized breakdown of materials, complexity factor, worker time, machine time, urgency surcharge, margin, shipping, and VAT so I can justify the price confidently. | Every line item adds up with zero rounding discrepancies; VAT can be toggled on/off; unit price per book is shown. |
| **US-04** | Textile Designer | As a designer, I want to generate a clean, printable customer quotation sheet (PDF/Print) without exposing internal studio labour/machine costs by default. | Tab 2 renders a formatted quotation with Quote ID, customer details, fabric schedule, and totals; internal cost audit is opt-in. |
| **US-05** | Sales Manager | As a sales manager, I want automatic guardrails when margin drops below the commercial threshold or book volume exceeds studio capacity so high-risk quotes trigger approval warnings. | Margins < 15% are blocked; margins 15–24.9% and orders ≥ 500 books raise visible manager-approval advisories. |
| **US-06** | Operations / Pricing Admin | As an operations lead, I want to adjust material prices, hourly rates, or max-swatch limits in external configuration without editing code so the CPQ stays accurate as mill costs fluctuate. | Editing `rules.json` or `costing_data.json` (or applying overrides in Tab 3 Sandbox) immediately updates validation and quote totals. |

---

## 3. Functional Requirements

| ID | Category | Requirement Description |
|----|----------|-------------------------|
| **FR-01** | Material Selection | Support configuring multiple upholstery fabrics (Woven Wool, Plush Velvet, Linen Blend, Performance Chenille, Recycled Polyester, Contract Leatherette) with per-fabric colourway counts. |
| **FR-02** | Book Specification | Support specifying book quantity (volume tiers), swatch dimensions (`Standard 100×150 mm`, `Large 150×200 mm`), and binding type (`Ring-Bound Studio Binder`, `Waterfall Hanger Card`, `Hardback Architectural Book`). |
| **FR-03** | Schedule & Urgency | Accept a customer `required_date`, compute available working days (Mon–Fri), add finishing/volume lead-time buffers, and classify as `Standard`, `Express Rush`, or `Impossible`. |
| **FR-04** | Additional Requirements | Support optional `Custom Cover Foil Embossing`, `BS 5852 Fire-Retardancy (FR) Label`, and `Bespoke Branded Backing Cards`, accounting for setup costs, per-unit costs, machine/worker time, and complexity weights. |
| **FR-05** | Itemized Materials Cost | Calculate gross fabric cost (swatch count × unit cost × size multiplier), apply volume discount tier, add net binding materials and extras setup/unit costs. |
| **FR-06** | Complexity Factor | Calculate a transparent additive complexity multiplier combining distinct fabric count, colour variety above threshold, heavyweight fabrics, weighted material handling complexity, and additional finishes, capped at `max_complexity_factor`. |
| **FR-07** | Worker & Machine Time | Calculate setup + complexity-adjusted production run hours for studio workers (cutting, mounting, binding, QA, extras) × hourly rate, plus cutting & binding/embossing machine setup/run hours × machine hourly rates. |
| **FR-08** | Customer Quote & VAT | Compute `Base Cost + Urgency Surcharge + Configurable Margin (%) + Weight/Zone/Urgency Shipping + Optional UK VAT (20%)`, plus per-book unit prices. |
| **FR-09** | Live Visual Preview | Render a real-time schematic preview of the physical sample book reflecting binding construction, colour palette swatches, embossing/FR badges, and swatch capacity meter. |
| **FR-10** | Printable Quote View | Provide a dedicated, print-styled Customer Quote Sheet (`@media print` PDF-ready) with unique Quote ID (`PT-YYYYMMDD-XXXXXX`) and optional internal cost audit toggle. |
| **FR-11** | Live Sandbox Inspector | Provide an in-app **Rules & Costing Data Sandbox** displaying live JSON configs and allowing instant override testing with zero code changes. |
| **FR-12** | Standalone Delivery | Package the prototype as a zero-setup Windows executable (`PikeTextilesCPQ.exe`) that launches the local server and opens the browser automatically. |

---

## 4. Non-Functional Requirements

| ID | Quality Attribute | Target / Specification |
|----|-------------------|------------------------|
| **NFR-01** | Separation of Concerns | Strict decoupling between `config/rules.json` + `rules_engine.py`, `config/costing_data.json` + `costing_engine.py`, and `src/pike_cpq/static/` (zero hardcoded pricing math or rule constants in the UI). |
| **NFR-02** | Determinism & Auditability | Domain engines are pure, stateless functions operating on frozen (immutable) Pydantic v2 models; identical inputs always yield bit-for-bit identical outputs. |
| **NFR-03** | Performance | `POST /api/quote` responds in < 50 ms locally so live UI re-calculation feels instantaneous as designers adjust sliders and steppers. |
| **NFR-04** | Financial Consistency | Component subtotals are rounded cleanly to 2 decimal places (`GBP`) prior to parent summation so displayed line items always sum to the exact displayed total. |
| **NFR-05** | Testability & Quality | ≥ 90% automated test coverage (`pytest`), strict static typing (`mypy --strict` clean), and linting (`ruff` clean). |
| **NFR-06** | Usability & Accessibility | Responsive editorial interface readable on desktop and tablet viewports, keyboard navigable, with clear status hierarchy (green/amber/red) and tabular numerals. |
| **NFR-07** | Portability | Runs identically via Python/Uvicorn, serverless cloud deployment (Vercel/Render), and bundled PyInstaller Windows `.exe`. |

---

## 5. Business & Configuration Rules (`config/rules.json`)

| Rule ID | Rule Name | Configured Constraint (Prototype) | Enforcement |
|---------|-----------|-----------------------------------|-------------|
| **BR-01** | Book Quantity Range | Min `1`, Max `2,500` books; `≥ 500` triggers Production Manager approval. | Error / Warning |
| **BR-02** | Binding Swatch Capacity | Max `24` swatches for Ring-Bound & Hardback; Max `36` swatches for Waterfall. | Blocking Error |
| **BR-03** | Fabric Variety & Colours | Max `6` distinct fabrics per book; `1–16` colourways per selected fabric; no duplicates. | Blocking Error |
| **BR-04** | Material–Binding Compatibility | `Contract Leatherette` is disallowed on `Waterfall Hanger Card` due to stiffness/drape limits. | Blocking Error |
| **BR-05** | Finishing Compatibility | `Custom Cover Foil Embossing` is disallowed on `Waterfall Hanger Card` (no rigid cover). | Blocking Error |
| **BR-06** | Lead-Time Feasibility | Standard ≥ `10` working days; Express ≥ `5` working days (+`2`d embossing, +`1`d FR, +`3`d for ≥ `250` books). Below Express minimum is blocked as Impossible. | Warning (Express) / Error (Impossible) |
| **BR-07** | Margin Guardrails | Floor `15.0%` (blocked below); Cap `75.0%` (blocked above); `< 25.0%` triggers Sales Manager approval. | Error / Warning |
| **BR-08** | Three-Piece Suite Advisory | Orders with `< 6` swatches trigger an advisory note suggesting primary, accent, and trim coverage. | Advisory Warning |

---

## 6. MoSCoW Prioritization

### Must Have (Delivered in Prototype)
- Multi-material & colourway configuration with live visual swatch book preview.
- Strict separation of `rules.json`, `costing_data.json`, pure Python domain engines, and thin UI.
- Complete itemized calculation: materials, volume discounts, complexity factor, worker time, machine time, urgency surcharge, margin, shipping, VAT.
- Live validation errors/warnings and manager-approval flags.
- Printable Customer Quote Sheet and Live Rules & Costing Sandbox tab.
- Automated `pytest` suite (96% coverage), `ruff`, `mypy`, and standalone `PikeTextilesCPQ.exe`.

### Should Have (Phase 2 — Production KTP Rollout)
- Persistent PostgreSQL rate-card storage with effective dating (`valid_from` / `valid_to`).
- Immutable Quote Snapshot persistence with full PDF generation and version history.
- Role-Based Access Control (RBAC) separating Designers, Sales Managers, and Pricing Admins.
- Maker-Checker approval workflow for low-margin or high-volume quotes.

### Could Have (Phase 3 — Enterprise Integration)
- Live ERP/Inventory sync (real-time fabric roll stock check and supplier mill cost feeds).
- CRM integration (HubSpot / Salesforce opportunity linking and automated customer email dispatch).
- Multi-currency quoting (GBP, EUR, USD) with daily FX rate snapshots.
- Production workshop scheduling calendar (finite capacity loading for cutting & embossing machines).

### Won't Have (Out of Scope for Prototype)
- Online payment processing or e-commerce checkout.
- Direct automated CAD/CAM cutter machine file (DXF/PLT) export.
