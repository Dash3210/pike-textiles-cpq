# Pike Textiles CPQ — Digital Decision Support Prototype

**University of Suffolk × Pike Textiles KTP Technical Assessment**  
**[Live Deployed App](https://pike-textiles-cpq.vercel.app)** · **[GitHub Repository](https://github.com/Dash3210/pike-textiles-cpq)**

A web-based Configure-Price-Quote (CPQ) application for bespoke upholstery swatch sample books (three-piece furniture suites), built with **strict separation** between Business Rules, Costing & Pricing Data, and the UI Presentation Layer.

![Pike Textiles CPQ Live Application](docs/diagrams/app_screenshot.png)

> **Illustrative Data Notice:** All fabric unit costs, worker/machine hourly rates, setup times, lead times, and shipping bands are realistic illustrative estimates externalized in `config/costing_data.json` and `config/rules.json`.

---

## Core Architectural Separation

| Layer | Location | Responsibility |
|-------|----------|----------------|
| **1. Business Rules** | `config/rules.json` + `src/pike_cpq/rules_engine.py` | Pure, stateless validation of swatch limits (`24` Ring-Bound/Hardback, `36` Waterfall), quantity bounds, material–binding & embossing compatibility, working-day lead times, and margin guardrails. Zero monetary values. |
| **2. Costing & Pricing** | `config/costing_data.json` + `src/pike_cpq/costing_engine.py` | Pure, stateless calculation of materials, volume discounts, additive complexity factor, worker setup/run hours, machine setup/run hours, rush surcharges, margin, weight-based shipping, and optional UK VAT. Zero business-rule logic. |
| **3. UI Presentation** | `src/pike_cpq/static/` (`index.html`, `styles.css`, `app.js`) | Warm editorial textile-studio UI consuming `/api/meta`, `/api/quote`, and `/api/config` only. **Zero hardcoded pricing math or rule thresholds.** Includes a live **Rules & Costing Sandbox** tab to prove zero-code-change configurability. |

![Prototype Architecture](docs/diagrams/architecture.png)

---

## Quick Start

### Option A: Zero-Setup Windows Executable (Recommended for Reviewers)
Double-click **`dist/PikeTextilesCPQ.exe`**.  
It starts the local FastAPI server on a free `127.0.0.1` port and automatically opens the CPQ web application in your default browser.

### Option B: Run from Python Source
```bash
python -m venv .venv
.venv\Scripts\activate      # On macOS/Linux: source .venv/bin/activate
pip install -e ".[dev]"
pike-cpq                    # Starts server & opens browser (or: uvicorn pike_cpq.api:app --reload)
```

### Option C: 1-Click Cloud Deployment
- **Vercel:** Connect this repository — `vercel.json` and `api/index.py` are preconfigured for zero-config Python ASGI deployment.
- **Render:** Use the included `render.yaml` Blueprint (`uvicorn pike_cpq.api:app --host 0.0.0.0 --port $PORT`).

---

## Documentation Package (`docs/`)

1. **[01_REQUIREMENTS.md](docs/01_REQUIREMENTS.md)** — Functional & Non-Functional Requirements, Business Rules, User Stories, and MoSCoW prioritization.
2. **[02_ARCHITECTURE.md](docs/02_ARCHITECTURE.md)** — Prototype architecture, data flow, and **Scaling to Production** roadmap (PostgreSQL effective-dated rate cards, immutable Quote Snapshots, JSON-Logic/OPA rule engine, RBAC, ERP/CRM integration, full audit trail) with vector & PNG diagrams.
3. **[03_UI_DESIGN.md](docs/03_UI_DESIGN.md)** — Annotated UI wireframes (`docs/diagrams/wireframe.png`) and UX rationale for all three views.
4. **[04_AI_DISCLOSURE_AND_PROMPTS.md](docs/04_AI_DISCLOSURE_AND_PROMPTS.md)** — Mandatory AI disclosure (Antigravity, Google DeepMind), verbatim prompts, human design decisions, and verification log.

---

## Verification & Quality Results

| Check | Command | Result |
|-------|---------|--------|
| **Unit, Integration & Smoke Tests** | `pytest` | **28 / 28 passed** |
| **Code Coverage** | `pytest --cov=pike_cpq` | **96% total coverage** (`api.py` 100%, `config_loader.py` 100%, `models.py` 100%, `costing_engine.py` 99%, `rules_engine.py` 96%) |
| **Linting** | `ruff check src tests api` | **0 warnings / All checks passed** |
| **Static Type Checking** | `mypy src` (`strict = true`) | **0 issues in 8 source files** |
| **Windows Executable** | `dist/PikeTextilesCPQ.exe` | **Verified end-to-end** (`/api/health`, `/api/meta`, `/api/quote` = `£398.90`, live UI screenshot captured) |

---

## Project Structure

```text
pike-textiles-cpq/
├── config/
│   ├── rules.json                   # Externalized business rules (zero pricing)
│   └── costing_data.json            # Externalized costing rates (illustrative)
├── src/pike_cpq/
│   ├── config_loader.py             # Frozen Pydantic v2 config schemas & deep-merge
│   ├── models.py                    # Immutable domain request/response models
│   ├── rules_engine.py              # Pure stateless business-rule evaluator
│   ├── costing_engine.py            # Pure stateless costing & pricing engine
│   ├── api.py                       # FastAPI endpoints (/api/meta, /api/quote, /api/config)
│   ├── launcher.py                  # Standalone desktop launcher (auto-port + browser)
│   ├── paths.py                     # Dev / serverless / PyInstaller _MEIPASS path resolver
│   └── static/                      # Editorial web UI (index.html, styles.css, app.js)
├── tests/                           # pytest unit, integration, and UI smoke suite
├── docs/                            # Requirements, Architecture, UI Design, AI Disclosure + diagrams
├── api/index.py                     # Vercel ASGI entry point
├── dist/PikeTextilesCPQ.exe         # Standalone Windows executable
├── pike_cpq.spec                    # Reproducible PyInstaller specification
├── vercel.json / render.yaml        # 1-click cloud deployment configs
└── pyproject.toml / requirements.txt
```
