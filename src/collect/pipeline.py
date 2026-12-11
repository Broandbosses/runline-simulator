"""Collection orchestrator combining demographic, scholarly, and behavioral priors."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from src.config import CACHE_DIR, RAW_DIR, SEEDS_DIR
from .behavioral import collect_behavioral
from .demographics import collect_demographics
from .http_utils import load_json_file, write_json_file
from .scholarly import collect_scholarly


def run_collection(
    *,
    live: bool = True,
    raw_dir: Path = RAW_DIR,
    seed_dir: Path = SEEDS_DIR,
    cache_dir: Path = CACHE_DIR,
) -> dict[str, Any]:
    """Run all Milestone 1 collectors and persist resolved priors to data/cache/."""
    demographics = collect_demographics(live=live, raw_dir=raw_dir, seed_dir=seed_dir)
    scholarly = collect_scholarly(live=live, raw_dir=raw_dir, seed_dir=seed_dir)
    behavioral = collect_behavioral(live=live, raw_dir=raw_dir, seed_dir=seed_dir)

    resolved = {
        "demographics": demographics,
        "scholarly": scholarly,
        "behavioral": behavioral,
        "summary": {
            "demographics_mode": demographics["collection_meta"]["mode"],
            "scholarly_mode": scholarly["collection_meta"]["mode"],
            "behavioral_mode": behavioral["collection_meta"]["mode"],
        },
    }
    write_json_file(cache_dir / "resolved_priors.json", resolved)
    return resolved


def load_resolved_priors(
    *,
    cache_dir: Path = CACHE_DIR,
    seed_dir: Path = SEEDS_DIR,
) -> dict[str, Any]:
    """Load cached resolved priors if present, otherwise assemble directly from seeds."""
    cached = cache_dir / "resolved_priors.json"
    if cached.exists():
        return load_json_file(cached)
    return run_collection(live=False, seed_dir=seed_dir, cache_dir=cache_dir)
