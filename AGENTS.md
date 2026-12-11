# AGENTS.md

Instructions for AI coding agents (including Google Antigravity local and cloud/Remote agents) working in `runline-simulator`.

## 1. Strict Isolation & Public Repository Policy
- **Separate from Runline production:** Never reference, import, or commit proprietary Runline (`runline.space`) application code, production API keys, internal records, or PII. Never route simulation traffic through Runline production budgets.
- **Clean-room MIT boundary:** This repository is MIT-licensed (`LICENSE`). Architectural ideas are inspired by MiroFish/OASIS, but do not copy AGPL-3.0 source code into this repo.
- **Never commit ignored data or secrets:** Keep `.env`, `data/raw/`, `data/cache/`, `data/runs/`, `data/personas/*.jsonl`, and `.venv/` untracked (enforced by `.gitignore`). Regenerate persona cohorts deterministically via `src.cli generate`.

## 2. Cloud-Agent Setup & Verification
Run commands from the repository root (note: tests resolve `data/seeds/...` relative to repo root):

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
python -m pytest -v
```

Zero third-party runtime dependencies are required (`pyproject.toml` only uses `pytest>=8.0` for `[dev]`).

## 3. Standard Workflow Commands
- **Collect priors (falls back cleanly to `data/seeds/` offline):**
  ```bash
  python -m src.cli collect --offline
  ```
- **Generate deterministic persona cohort:**
  ```bash
  python -m src.cli generate --count 100000 --seed 42 --output data/personas/personas.jsonl
  ```
- **Run simulation & render report:**
  ```bash
  python -m src.cli simulate --input data/personas/personas.jsonl --eval-pool-size 5000 --rounds 6 --sample-size 120 --anchors 16 --seeds 42,101,202,303,404 --market-profile realistic_day1_launch --season spring_pilot --output data/runs/baseline_ensemble.json
  python -m src.cli report --run data/runs/baseline_ensemble.json --format markdown
  ```

## 4. Repository Map
- `src/cli.py` — CLI entry point (`collect`, `generate`, `cohort`, `simulate`, `report`, `run-all`)
- `src/collect/` — Priors collection (`demographics.py`, `scholarly.py`, `behavioral.py`, `pipeline.py`)
- `src/generate/` — Deterministic O(1)-memory cohort sampling & optional anchor enrichment
- `src/simulate/` — Simulation engine, OASIS social feed, launch-funnel market model, shock interventions
- `src/analyze/` — Report rendering and recommendations
- `data/seeds/` — Curated fallback priors (`demographics_seed.json`, `scholarly_seed.json`, `behavioral_seed.json`, `market_traction_seed.json`)
- `docs/MARKET_RESEARCH_AND_LAUNCH_MODEL.md` — Empirical market, pricing, and launch-traction grounding
- `tests/` — Pytest suite covering collection fallbacks, determinism, realism/ablation, and CLI end-to-end flows
