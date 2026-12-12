# 03 — UI/UX Design & Annotated Wireframes
**University of Suffolk × Pike Textiles KTP Technical Assessment**

---

## 1. Design Philosophy: Warm Editorial Textile Studio

Pike Textiles operates in tactile, craft-led interior upholstery. Rather than a generic dark-mode dashboard or sterile spreadsheet form, the CPQ interface adopts a **warm editorial textile-studio aesthetic**:

- **Colour Palette:** Warm linen canvas (`#F6F1E8`), crisp studio card surfaces (`#FFFDF9`), woven neutral borders (`#DED4C3`), deep ink typography (`#1F2421`), Suffolk heritage forest green (`#244538`) for primary actions and quote emphasis, and muted terracotta (`#A44A3F`) / amber (`#A86414`) for rule violations and rush warnings.
- **Typography:** Classical serif display headers (`Georgia`) paired with clean sans-serif controls (`Segoe UI` / system UI) and `font-variant-numeric: tabular-nums` across all financial tables so GBP columns align cleanly. Zero external CDN font dependencies ensure the offline `.exe` renders identically without internet access.
- **Zero-Scroll Commercial Visibility:** On desktop viewports, the right-hand **Live Swatch Book Preview, Rule Validation Banner, and Proposed Quote Hero** stay sticky while the designer scrolls through materials, bindings, and finishes on the left.

---

## 2. Annotated UI Wireframes (All Three Views)

![Annotated UI Wireframes — Configurator, Printable Quote & Sandbox](diagrams/wireframe.png)

*(Vector source: [wireframe.svg](diagrams/wireframe.svg))*

---

## 3. View-by-View Design Rationale

### View 1: Designer CPQ Configurator & Live Swatch Book Visual Preview
1. **Order Brief & Quick Presets:** One-click presets (*3-Piece Suite*, *Luxury Express*, *Contract 300*) allow both designers and KTP interviewers to explore realistic scenarios in seconds.
2. **Material & Colourway Cards:** Each fabric displays realistic upholstery palette dots, composition, GSM weight, heavyweight badge, and illustrative per-swatch cost—all populated dynamically from `/api/meta`. Steppers (`- / +`) prevent invalid text input.
3. **Live Swatch Book Visual Preview:** A tactile schematic renders the chosen binding construction (ring-binder rings, waterfall spine, or gold-trimmed hardback spine), optional foil-embossed title, BS 5852 FR badge, and individual colour swatch tiles scaled to `Standard` vs. `Large`.
4. **Capacity Meter & Live Rule Banner:** Immediately beneath the preview, a colour-coded capacity bar (`10 / 24 swatches`) and structured alert cards surface errors or advisories directly from `rules_engine.py`, including the exact `rule_reference` key in `config/rules.json`.
5. **Transparent Itemized Breakdown:** Five clearly separated tables show Materials & Volume Tier, Complexity Factor components, Studio Worker Time (setup + complexity-adjusted run hours), Machine Time, and Commercial Quote Summary (Base Cost, Urgency Surcharge, Margin, Shipping, Ex/Inc VAT).

### View 2: Formal Customer Quotation Sheet (Printable / PDF)
- Designed specifically for customer presentation and one-click `window.print()` PDF export (`@media print` hides navigation chrome, buttons, and backgrounds).
- By default, **hides internal studio labour/machine costs and margin percentages** so the designer can hand the PDF directly to the customer.
- An explicit **"Include Internal Cost & Margin Analysis"** checkbox lets managers print an internal sign-off audit sheet when needed.

### View 3: Rules & Costing Data Sandbox (Separation-of-Concerns Proof)
- Displays `config/rules.json` and `config/costing_data.json` side-by-side in editable JSON panes.
- Includes four **Quick Demo Override** buttons (e.g., *Woven Wool £1.65 → £3.20*, *Ring-Bound Max Swatches 24 → 10*, *Worker Rate £24.50 → £32.00/hr*, *Min Margin Floor 15% → 28%*) so any reviewer can prove in one click that changing business rules or pricing data updates validation and pricing immediately with **zero code changes**.
- Active overrides display a persistent amber `Sandbox Override Active` pill in the top header and can be reverted cleanly via **Reset to Defaults**.

---

## 4. Accessibility & Responsive Behaviour

- **Semantic Landmarks:** Uses `<header>`, `<nav role="tablist">`, `<main>`, `<aside>`, and `<article>` with clear focus rings.
- **Responsive Breakpoints:** Transitions smoothly from 2-column studio grid (`> 1080px`) to single-column stacked layout on tablets and mobile devices (`≤ 1080px` and `≤ 680px`).
- **Status Redundancy:** Never relies on colour alone—every validation state pairs background tint with an explicit text label (`Configuration Valid`, `Advisory`, `Rule Blocked`).
