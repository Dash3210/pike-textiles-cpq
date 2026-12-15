# 04 — AI Disclosure, Prompts & Human Verification Log
**University of Suffolk × Pike Textiles KTP Technical Assessment**  
**Candidate:** Daksh Shah

---

## 1. Mandatory AI Tool Disclosure

In full accordance with the assessment guidelines, I explicitly disclose that I used **Antigravity (Google DeepMind)** as an AI coding and documentation assistant during the design, implementation, testing, and packaging of this CPQ prototype.

- **AI Assistant:** Antigravity (Google DeepMind)
- **Role of AI:** Project scaffolding, drafting Pydantic v2 schemas, FastAPI endpoints, pure domain engines, responsive HTML/CSS/JS presentation layer, pytest test cases, PyInstaller specification, SVG technical diagrams, and structured Markdown documentation.
- **Role of Candidate (Human Engineering Ownership):** Defining the domain scenario and strict architectural separation criteria, specifying the realistic upholstery costing and business-rule parameters, reviewing every calculation formula by hand, verifying automated test results (`pytest`, `ruff`, `mypy`), testing the standalone Windows `.exe` end-to-end, and validating the final submission package.

---

## 2. Verbatim Prompt(s) Used

### Primary Engineering & Documentation Prompt
> Build a complete, interview-ready prototype and documentation package for the **University of Suffolk × Pike Textiles KTP Technical Assessment** in `d:\Python\pike-textiles-cpq`.
>
> ### Scenario
> A customer has asked **Pike Textiles** to quote for a set of upholstery swatches to form a sample book for a three-piece suite of furniture. Using a web-based Configure-Price-Quote (CPQ) Digital Decision Support application, a Pike Textiles designer must be able to specify:
> - Materials (e.g., Woven Wool, Velvet, Linen Blend, Performance Chenille, Recycled Polyester, Leatherette) with realistic per-swatch material costs and handling complexity
> - Number and variety of colours for the set of swatches
> - Number of sample books (volume tiers / economies of scale)
> - Date required (standard lead time vs. rush/express production surcharge & capacity warning)
> - Additional requirements (swatch size standard/large, binding type ring-bound/waterfall/hardback, custom cover embossing, fire-retardancy FR certification label, bespoke backing cards)
>
> The system must calculate an itemized order cost covering:
> - Materials cost (by fabric type, swatch size, colour variety, and volume)
> - Complexity factor (distinct fabrics, colour count, special finishes/FR compliance)
> - Worker time (cutting, mounting, binding, QA inspection — setup + per-unit time × hourly rate)
> - Machine time (cutting/embossing/binding machine setup + run hours × machine hourly rate)
> - Proposed customer quote = Base Cost + Configurable Margin (%) + Shipping Cost (by weight/quantity & urgency) + VAT breakdown (optional toggle)
>
> ### Mandatory Engineering Constraint (Core Evaluation Criterion)
> **Strictly separate:**
> 1. **Configuration & Business Rules** (`config/rules.json` + `src/pike_cpq/rules_engine.py`) — e.g., max distinct swatches per sample book (24 standard / 36 waterfall), min/max book quantities, valid material-binding combinations, rush lead-time thresholds, minimum margin guardrails.
> 2. **Costing & Pricing Data** (`config/costing_data.json` + `src/pike_cpq/costing_engine.py`) — material unit costs, worker/machine hourly rates, setup times, complexity weights, volume discount tiers, margin rules, shipping weight/zone bands.
> 3. **UI Presentation Layer** (`src/pike_cpq/static/`) — clean, warm editorial textile-studio UI consuming `/api/meta`, `/api/quote`, and `/api/config` endpoints only; ZERO hardcoded pricing math or business constraint numbers.
>
> ### Exact Deliverables to Produce
> 1. `docs/01_REQUIREMENTS.md`: Functional Requirements, Non-Functional Requirements, Business/Configuration Rules, User Stories, and MoSCoW prioritization.
> 2. `docs/02_ARCHITECTURE.md` + `docs/diagrams/architecture.png` & `architecture.svg`: Prototype architecture diagram showing strict separation of UI, Rules Engine, Costing Engine, and Externalized Config Data, PLUS a **"Scaling to Production"** section & diagram (PostgreSQL effective-dated rate cards, immutable Quote Snapshots, declarative rule engine JSON-Logic/OPA with approval workflow, RBAC, ERP/CRM integration, full audit trail).
> 3. `docs/03_UI_DESIGN.md` + `docs/diagrams/wireframe.png`: Annotated UI sketches/wireframes for (1) Designer CPQ Configurator + Live Swatch Book Visual Preview, (2) Itemized Cost Breakdown & Printable Customer Quote, (3) Admin Rate-Card & Business Rules Inspector.
> 4. Full Working Web Application (`src/pike_cpq/`): Python FastAPI + Pydantic v2 backend with pure, immutable domain engines + polished responsive web UI featuring live validation errors from `rules.json`, transparent cost/time/margin/shipping breakdown, printable PDF quote view, and a live Rules & Costing Data Sandbox tab where changing a material cost or max-swatch limit updates the quote & validation immediately with zero code changes.
> 5. Comprehensive Automated Tests (`tests/`): `pytest` unit tests for `rules_engine.py` & `costing_engine.py`, FastAPI integration tests (`TestClient`), and UI smoke check. Target 90%+ coverage, `ruff` + `mypy` clean.
> 6. Working Executable (`dist/PikeTextilesCPQ.exe`): Packaged with PyInstaller (`--onefile`) so a Windows reviewer can double-click `PikeTextilesCPQ.exe` to start the local server and auto-open the app in their browser with zero setup. Test the `.exe` end-to-end.
> 7. Deployment & GitHub Readiness: Configure 1-click live deployment (Vercel/Render) and a crisp `README.md` with screenshots, architecture summary, test results, and run instructions.
> 8. Mandatory AI Disclosure (`docs/04_AI_DISCLOSURE_AND_PROMPTS.md`): Explicitly disclose Antigravity (Google DeepMind), include all verbatim prompts used, and document human design decisions, assumptions, and verification.
> 9. Final Submission Bundle (`Daksh_Shah_Pike_Textiles_KTP_CPQ.zip`): Clean source code, `docs/`, `tests/`, `README.md`, and `dist/PikeTextilesCPQ.exe` (excluding `.venv`, `__pycache__`, `.git`, `build/`), verified by extracting and running cleanly.

### Follow-Up Prompts Used
2. **UI Polish & Mobile Hardening:**
   > Apply UI craft-floor polish, GPU-only motion, and mobile responsiveness hardening to the Pike Textiles CPQ frontend without introducing any hardcoded pricing math or rule thresholds.
3. **Production Deployment & Pre-Submission Audit:**
   > Audit the repository, documentation, automated test suite, and submission ZIP archive; deploy the application live to Vercel (`https://pike-textiles-cpq.vercel.app`) and verify `/`, `/api/health`, `/api/meta`, and `/api/quote` end-to-end.

---

## 3. Key Human Design Decisions & Domain Assumptions

1. **Additive, Capped Complexity Factor Applied Only to Variable Labour Run Time:**
   - Rather than arbitrarily multiplying raw material costs by a complexity factor (which would distort fabric purchasing reality), complexity scales variable studio handling/cutting/mounting/binding/QA run hours while keeping fixed machine/setup times unscaled. This reflects real textile workshop ergonomics and remains 100% auditable.
2. **Penny-Exact Financial Summation:**
   - Every intermediate component (`fabric_net_gbp`, `binding_net_gbp`, `worker_cost`, `machine_cost`, `margin_gbp`, `shipping`, `vat_gbp`) is rounded to 2 decimal places before summing into parent totals. This guarantees that a customer or accountant adding the displayed lines on paper will never encounter a 1p rounding mismatch.
3. **Strict Architectural Guardrails:**
   - `rules_engine.py` imports zero costing structures; `costing_engine.py` imports zero rules structures; `app.js` contains zero pricing math or rule thresholds (enforced by automated smoke test `test_frontend_js_contains_no_hardcoded_pricing_rates`).
4. **Offline-Resilient Desktop Executable:**
   - System serif/sans font stacks and self-contained static assets ensure `PikeTextilesCPQ.exe` runs with zero external CDN dependencies and automatically selects a free localhost port if `8765` is occupied.
5. **Illustrative Rate Card Assumptions:**
   - All fabric costs (`£0.95`–`£2.10`/standard swatch), worker rate (`£24.50`/hr), cutting machine rate (`£38.00`/hr), binding/embossing machine rate (`£44.00`/hr), UK VAT (`20%`), and lead times (`10` working days standard / `5` express) are explicitly labelled as realistic UK illustrative estimates throughout the UI and documentation.

---

## 4. Verification Summary

| Verification Activity | Result |
|-----------------------|--------|
| **Hand-Verified Reference Calculation** | Verified `10` Ring-Bound books (4 Woven Wool + 4 Linen Blend, Standard, 35% margin, UK Mainland, 20% VAT) line-by-line: Materials `£158.00` + Worker `£51.65` (2.1081 hrs, complexity `1.255×`) + Machine `£25.46` = Base `£235.11` + Margin `£82.29` + Shipping `£15.02` = Ex VAT `£332.42` + VAT `£66.48` = **Inc VAT `£398.90`** (automated in `test_hand_verified_reference_calculation`). |
| **Automated Test Suite (`pytest --cov`)** | 28/28 tests passing, **96% total coverage** (`api.py` 100%, `config_loader.py` 100%, `models.py` 100%, `costing_engine.py` 99%, `rules_engine.py` 96%). |
| **Static Analysis (`ruff` & `mypy --strict`)** | `ruff check src tests api` clean (0 warnings); `mypy src` clean (0 errors across 8 modules). |
| **TDD Defect Caught Early** | `test_find_available_port_returns_valid_port` caught an edge case where `preferred=0` returned `0` instead of the OS-assigned ephemeral port; fixed immediately in `launcher.py`. |
| **Standalone `.exe` End-to-End Test** | Built `dist/PikeTextilesCPQ.exe` via PyInstaller `--onefile`, launched headless, verified `/api/health`, `/api/meta`, `/api/quote`, and UI rendering in a live browser. |
| **ZIP Archive Clean-Room Verification** | Extracted `Daksh_Shah_Pike_Textiles_KTP_CPQ.zip` to an isolated temp directory and verified clean contents and executable startup. |
