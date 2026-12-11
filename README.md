# runline-simulator

A public, standalone, near-zero-cost persona discovery, deterministic cohort generation, and multi-agent simulation harness for evaluating **Runline** (`runline.space`).

> **Strict Isolation & Public Repository Policy**
> - `runline-simulator` is **completely separate** from the proprietary Runline application codebase and **never** routes traffic, API keys, or spend through Runline's production AI credits or budgets.
> - Raw downloaded datasets (`data/raw/`), caches (`data/cache/`), simulation run outputs (`data/runs/`), and `.env` files are excluded via `.gitignore`. Never commit secrets, API keys, PII, or internal records.

---

## Licensing & Third-Party Attribution

* **This repository** is licensed under the **MIT License** (see `LICENSE`).
* **Architectural inspiration & AGPL-3.0 awareness:** The multi-round discussion loop, compact rolling agent memory, stratified active sampling, and shock-injection design draw conceptual inspiration from **MiroFish** (AGPL-3.0) and **OASIS**-style social simulation frameworks. This repository is a clean-room, standalone Python implementation containing zero copied AGPL-3.0 code and zero proprietary Runline code.

---

## Architecture & Methodology

1. **Milestone 1 — Dataset & Behavioral Priors (`src/collect/`):**
   * **Demographics, Funding & Non-Work Context (`demographics.py`):** Queries public `nvidia/Nemotron-Personas-USA` aggregates via the Hugging Face Datasets Server API (retaining strictly PII-free region/age/education/STEM counts and anonymized hobbies) + **NIH RePORTER v2** active FY2025 mechanisms (`F31`, `F32`, `K99`, `R01`, `R43/R44`), blended with U.S. Census / BLS STEM priors (`data/seeds/demographics_seed.json`).
   * **Scholarly & Tool Footprint (`scholarly.py`):** Queries **OpenAlex** (8 disciplines + institution types), **PubMed Central (PMC E-utilities)** tool mentions (`GraphPad Prism`, `ImageJ`, `Excel`, `RStudio`, `EndNote`, `Zotero`, `Benchling`, `LabArchives`), and **Zenodo** open-science deposits (`RO-Crate`, `BagIt`, `FAIR data`), falling back to `data/seeds/scholarly_seed.json`.
   * **Personality & Community Priors (`behavioral.py`):** Models Big Five (OCEAN) + risk tolerance distributions and workflow/grievance patterns grounded in public discussions across **Reddit** (16 scientific/academic subreddits via Arctic Shift), **Stack Exchange** (`bioinformatics`, `stats`, `biology`, `academia`), **Hacker News** (Algolia), **Scientific Discourse Forums** (Posit/RStudio, Galaxy Help, Jupyter), **Mastodon** (`#openscience`, `#AcademicChatter`, `#bioinformatics`, `#rstats`), and **GitHub** issues, falling back cleanly to `data/seeds/behavioral_seed.json`.

2. **Milestone 2 — Deterministic Combinatorial Persona Generation (`src/generate/`):**
   * Uses a seeded PRNG (`--seed`, default `42`) and O(1)-memory streaming (`stream_personas_jsonl`) to generate **1,000 to 500,000+ unique personas** into `data/personas/personas.jsonl` at **zero LLM cost** (`data/personas/*.jsonl` is gitignored so large cohorts never exceed GitHub's 100 MB limit; regenerate deterministically on any clone).
   * Captures `sector` (`academic`, `industry`, `government_nonprofit`), **13 institution types** (including R1/R2 universities, teaching colleges, medical centers, community biolabs, biotech startups, pharma/CROs, diagnostics, agtech/food/env testing labs, biostats consulting firms, national labs, public health agencies, nonprofits), **9 career stages** (including `statistician_data_analyst`), **non-competitor / general-office stacks** (paper + Excel/Word/Google Docs only) alongside ELN/Prism incumbents, `runline_feature_interests`, pricing/policy sensitivities, and open-standard posture.
   * **Optional low-cost/local anchor enrichment (`--enrich-anchors`):** Optionally refines spotlight quotes via user-supplied `SIM_LLM_BASE_URL` and `SIM_LLM_MODEL`. Off by default.

3. **Milestone 3 — OASIS / MiroFish-Inspired Simulation & Launch Funnel (`src/simulate/`, `src/analyze/`, `src/cli.py`):**
   * **Status-quo retention & `belief_inertia`:** Heterogeneous `belief_inertia` (`[0.42, 0.94]`) and status-quo hysteresis prevent unrealistic instant stance flips.
   * **Lab clusters vs. independent solo adopters:** Groups team-bound researchers into lab clusters (with PI `.docx` and industry InfoSec/SOC 2 vetoes) while letting independent grad students, postdocs, undergrads, and statisticians adopt tools solo.
   * **Hard blockers vs. tolerable friction:** Separates non-negotiable gates (EU/EEA/UK/CH geo-block, HIPAA/PHI without BAA, SOC 2 / 21 CFR Part 11 / GxP, mandatory "Coming soon" Lab/Compliance tiers) from tolerable friction (`.docx` export gap, desktop-only/no offline, Quantify bundle limits, Justin triggers, `$18/mo` / `100`-credit caps).
   * **OASIS ranked social feed (`social_feed.py`):** Supports `lurk` / `read` / `post` / `exit` actions, personalized feed ranking, upvotes/downvotes, follow edges, multi-turn `FeedReply` debates, usage-driven `100`-credit wall tracking, and optional `--llm-dialogue` (`--max-llm-turns`) via any OpenAI-compatible endpoint (e.g., local Ollama or DeepSeek).
   * **Real-world launch & PLG funnel (`market.py`, `docs/MARKET_RESEARCH_AND_LAUNCH_MODEL.md`):** Models Day-1 cold-start awareness (`0.5%`), mid-project lock deferral, academic seasonality (`--season fall_chaos|spring_pilot|summer_golive`), 4–9 month institutional VRA lag, and `D1 -> D7 -> D30` retention curves.
   * **Runline 1–10 Benchmark Scorecard (`scorecard_1_10`):** Evaluates Runline `1.0–10.0` overall, across 6 dimensions (`workflow_and_feature_suite`, `pricing_and_tier_value`, `open_standards_and_provenance`, `compliance_and_access_readiness`, `ai_and_ux_ergonomics`, `competitor_comparison_rating`), across all 9 Runline feature pillars, and head-to-head against incumbent stacks (`Benchling`, `GraphPad Prism`, `RStudio/SAS/Quarto`, `Paper + Excel/Word/Google`).
   * **Multi-seed ensembles & staged roadmaps:** `--seeds`, `--ensemble-count`, and `--shock-schedule`:
     * `lift_geo_block`, `launch_lab_and_compliance_tiers`, `enable_hipaa_baa`, `ship_docx_and_mobile_offline`, `tune_justin_and_quantify`, `competitor_price_hike`, `pro_price_drop_12`, `no_signup_interactive_sandbox`, `summer_semester_launch_window`

---

## Quickstart & Cloud-Agent Setup

Create a virtual environment and install dev dependencies (`pytest`):

```bash
# Linux / macOS (or Cloud Agents)
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"

# Windows PowerShell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
```

> **Note for Cloud Agents:** Large `.jsonl` cohorts (`data/personas/*.jsonl`) and raw/cached data (`data/raw/`, `data/cache/`) are gitignored to keep the public repo clean and below GitHub's 100 MB limit. After cloning, run `collect` (optional; falls back cleanly to `data/seeds/`) and `generate` to deterministically recreate your local cohort in seconds.

```bash
# 1. Collect live priors (or pass --offline to use curated seeds only)
python -m src.cli collect

# 2. Deterministically generate a persona pool (e.g. 10,000 or 500,000)
python -m src.cli generate --count 100000 --seed 42 --output data/personas/personas.jsonl

# 3. Inspect cohort distributions
python -m src.cli cohort --input data/personas/personas.jsonl

# 4. Run a 5-seed ensemble baseline (free, deterministic + OASIS social graph)
python -m src.cli simulate --input data/personas/personas.jsonl --eval-pool-size 5000 --rounds 6 --sample-size 120 --anchors 16 --seeds 42,101,202,303,404 --market-profile realistic_day1_launch --season spring_pilot --output data/runs/baseline_ensemble.json

# 5. Run a staged roadmap simulation with optional DeepSeek/Ollama live LLM threads
# (Set SIM_LLM_BASE_URL, SIM_LLM_MODEL, and optional SIM_LLM_API_KEY in env or .env)
python -m src.cli simulate --input data/personas/personas.jsonl --eval-pool-size 3000 --rounds 6 --sample-size 100 --anchors 16 --shock-schedule "1:no_signup_interactive_sandbox;3:ship_docx_and_mobile_offline,tune_justin_and_quantify;5:lift_geo_block,launch_lab_and_compliance_tiers" --llm-dialogue --max-llm-turns 12 --output data/runs/roadmap_llm.json

# 6. Render report from a saved run
python -m src.cli report --run data/runs/roadmap_llm.json --format markdown
```

---

## Testing

```bash
python -m pytest -v
```
