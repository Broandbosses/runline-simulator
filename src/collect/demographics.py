"""Demographic, occupational & non-work lifestyle priors collector.

Anchors distributions using:
1. Paginated public nvidia/Nemotron-Personas-USA aggregates via Hugging Face
   Datasets Server API (default 2,000 rows: U.S. Census regions, STEM share,
   anonymized hobbies/non-work contexts).
2. Public NIH RePORTER v2 API active project counts by training/career mechanism
   (F31 PhD, F32 Postdoc, K99 Transition, R01 PI, R43/R44 Biotech SBIR).
Falls back cleanly to curated U.S. Census / BLS seed weights. Never stores PII.
"""

from __future__ import annotations

import ast
import logging
import os
from collections import Counter
from pathlib import Path
from typing import Any

from src.config import RAW_DIR, SEEDS_DIR
from .http_utils import fetch_json, load_json_file, normalize_weights, post_json, write_json_file

logger = logging.getLogger(__name__)

NEMOTRON_BASE_URL = (
    "https://datasets-server.huggingface.co/rows"
    "?dataset=nvidia%2FNemotron-Personas-USA&config=default&split=train"
)

NIH_REPORTER_URL = "https://api.reporter.nih.gov/v2/projects/search"
NIH_CAREER_MECHANISMS: dict[str, list[str]] = {
    "phd_fellowship_F31": ["F31"],
    "postdoc_fellowship_F32": ["F32"],
    "k99_transition": ["K99"],
    "pi_research_R01": ["R01"],
    "biotech_sbir_R43_R44": ["R43", "R44"],
}

STATE_TO_CENSUS_REGION = {
    "CT": "US-Northeast", "ME": "US-Northeast", "MA": "US-Northeast", "NH": "US-Northeast",
    "RI": "US-Northeast", "VT": "US-Northeast", "NJ": "US-Northeast", "NY": "US-Northeast", "PA": "US-Northeast",
    "IL": "US-Midwest", "IN": "US-Midwest", "MI": "US-Midwest", "OH": "US-Midwest", "WI": "US-Midwest",
    "IA": "US-Midwest", "KS": "US-Midwest", "MN": "US-Midwest", "MO": "US-Midwest", "NE": "US-Midwest",
    "ND": "US-Midwest", "SD": "US-Midwest",
    "DE": "US-South", "FL": "US-South", "GA": "US-South", "MD": "US-South", "NC": "US-South",
    "SC": "US-South", "VA": "US-South", "DC": "US-South", "WV": "US-South", "AL": "US-South",
    "KY": "US-South", "MS": "US-South", "TN": "US-South", "AR": "US-South", "LA": "US-South",
    "OK": "US-South", "TX": "US-South",
    "AZ": "US-West", "CO": "US-West", "ID": "US-West", "MT": "US-West", "NV": "US-West",
    "NM": "US-West", "UT": "US-West", "WY": "US-West", "AK": "US-West", "CA": "US-West",
    "HI": "US-West", "OR": "US-West", "WA": "US-West",
}

STEM_OCCUPATION_KEYWORDS = (
    "scientist", "biolog", "chemist", "research", "lab", "data", "statist",
    "engineer", "medical", "clinical", "professor", "analyst", "technician", "microbi",
)


def _parse_hobbies(raw_hobbies: Any) -> list[str]:
    if isinstance(raw_hobbies, list):
        return [str(x).strip() for x in raw_hobbies if str(x).strip()]
    if isinstance(raw_hobbies, str):
        stripped = raw_hobbies.strip()
        if stripped.startswith("[") and stripped.endswith("]"):
            try:
                parsed = ast.literal_eval(stripped)
                if isinstance(parsed, list):
                    return [str(x).strip() for x in parsed if str(x).strip()]
            except (ValueError, SyntaxError):
                return []
    return []


def _extract_nemotron_aggregates(rows: list[dict[str, Any]], seed_data: dict[str, Any]) -> dict[str, Any]:
    """Compute strictly PII-free aggregate counts from Nemotron-Personas-USA rows."""
    us_region_counts = {"US-Northeast": 0, "US-Midwest": 0, "US-South": 0, "US-West": 0}
    stem_region_counts = {"US-Northeast": 0, "US-Midwest": 0, "US-South": 0, "US-West": 0}
    edu_counts: Counter[str] = Counter()
    stem_edu_counts: Counter[str] = Counter()
    hobby_counts: Counter[str] = Counter()
    stem_occupation_count = 0
    age_values: list[int] = []
    stem_age_values: list[int] = []

    for item in rows:
        row = item.get("row", {}) if isinstance(item, dict) else {}
        state = str(row.get("state", "")).strip().upper()
        region = STATE_TO_CENSUS_REGION.get(state)
        if region:
            us_region_counts[region] += 1
        edu = str(row.get("education_level", "")).strip()
        if edu:
            edu_counts[edu] += 1
        age = row.get("age")
        if isinstance(age, int) and 18 <= age <= 85:
            age_values.append(age)

        occ = str(row.get("occupation", "")).lower()
        field = str(row.get("bachelors_field", "")).lower()
        is_stem = any(kw in occ or kw in field for kw in STEM_OCCUPATION_KEYWORDS)
        if is_stem:
            stem_occupation_count += 1
            if region:
                stem_region_counts[region] += 1
            if edu:
                stem_edu_counts[edu] += 1
            if isinstance(age, int) and 18 <= age <= 85:
                stem_age_values.append(age)

        for h in _parse_hobbies(row.get("hobbies_and_interests_list"))[:3]:
            cleaned = h.lower()
            if 3 <= len(cleaned) <= 45 and not any(ch.isdigit() for ch in cleaned):
                hobby_counts[cleaned] += 1

    merged = dict(seed_data["region_weights"])
    total_us_emp = sum(us_region_counts.values())
    if total_us_emp >= 10:
        us_share = sum(v for k, v in merged.items() if k.startswith("US-"))
        for k, cnt in us_region_counts.items():
            emp_frac = cnt / total_us_emp
            seed_frac = merged[k] / max(us_share, 1e-6)
            merged[k] = round(us_share * (0.5 * emp_frac + 0.5 * seed_frac), 6)

    top_hobbies = [f"enjoys {h} outside the lab" for h, _ in hobby_counts.most_common(24)]
    return {
        "sample_rows_inspected": len(rows),
        "stem_related_rows_in_sample": stem_occupation_count,
        "empirical_us_region_counts": us_region_counts,
        "stem_us_region_counts": stem_region_counts,
        "empirical_education_counts": dict(edu_counts),
        "stem_education_counts": dict(stem_edu_counts),
        "mean_sample_age": round(sum(age_values) / len(age_values), 2) if age_values else None,
        "stem_mean_age": round(sum(stem_age_values) / len(stem_age_values), 2) if stem_age_values else None,
        "top_anonymized_non_work_contexts": top_hobbies,
        "blended_region_weights": normalize_weights(merged),
    }


def _collect_nih_reporter_mechanisms() -> dict[str, int]:
    """Query active FY2025 NIH RePORTER award counts across training & research mechanisms."""
    counts: dict[str, int] = {}
    for label, codes in NIH_CAREER_MECHANISMS.items():
        payload = post_json(
            NIH_REPORTER_URL,
            {
                "criteria": {
                    "fiscal_years": [2025],
                    "activity_codes": codes,
                    "include_active_projects": True,
                },
                "offset": 0,
                "limit": 1,
            },
            timeout=10.0,
        )
        counts[label] = int(payload.get("meta", {}).get("total", 0))
    return counts


def collect_demographics(
    *,
    live: bool = True,
    pages: int = 20,
    page_size: int = 100,
    raw_dir: Path = RAW_DIR,
    seed_dir: Path = SEEDS_DIR,
) -> dict[str, Any]:
    """Collect demographic distributions from Nemotron-Personas-USA & NIH RePORTER or fallback."""
    seed_data = load_json_file(seed_dir / "demographics_seed.json")
    result = dict(seed_data)
    result["collection_meta"] = {
        "collector": "demographics",
        "mode": "fallback",
        "source": seed_data.get("source", "curated_seed"),
        "reason": "live_disabled" if not live else "not_attempted",
    }

    if not live:
        return result

    headers: dict[str, str] = {}
    hf_token = os.environ.get("HF_TOKEN", "").strip()
    if hf_token:
        headers["Authorization"] = f"Bearer {hf_token}"

    all_rows: list[dict[str, Any]] = []
    nih_counts: dict[str, int] = {}
    sources_used: list[str] = []

    try:
        for page_idx in range(pages):
            offset = page_idx * page_size
            url = f"{NEMOTRON_BASE_URL}&offset={offset}&length={page_size}"
            payload = fetch_json(url, timeout=12.0, headers=headers)
            batch = payload.get("rows", [])
            if not batch:
                break
            all_rows.extend(batch)

        if not all_rows:
            raise ValueError("Datasets server returned 0 rows for Nemotron-Personas-USA")

        aggregates = _extract_nemotron_aggregates(all_rows, seed_data)
        sources_used.append("huggingface:nvidia/Nemotron-Personas-USA")

        try:
            nih_counts = _collect_nih_reporter_mechanisms()
            aggregates["nih_reporter_fy2025_active_projects"] = nih_counts
            sources_used.append("nih_reporter_v2")
        except Exception as nih_exc:
            logger.warning("NIH RePORTER optional enrichment failed (%s); continuing.", nih_exc)

        write_json_file(raw_dir / "nemotron_usa_summary.json", aggregates)
        result["region_weights"] = aggregates["blended_region_weights"]
        if aggregates["top_anonymized_non_work_contexts"]:
            result["non_work_contexts"] = list(seed_data["non_work_contexts"]) + aggregates[
                "top_anonymized_non_work_contexts"
            ][:16]
        result["collection_meta"] = {
            "collector": "demographics",
            "mode": "live",
            "source": " + ".join(sources_used) + " + census_bls_seed",
            "rows_sampled": aggregates["sample_rows_inspected"],
            "stem_related_rows": aggregates["stem_related_rows_in_sample"],
            "nih_mechanisms_queried": len(nih_counts),
            "raw_summary_path": str((raw_dir / "nemotron_usa_summary.json").as_posix()),
        }
        logger.info(
            "Demographics collector succeeded live (%d Nemotron rows, %d NIH mechanisms).",
            aggregates["sample_rows_inspected"],
            len(nih_counts),
        )
    except Exception as exc:
        logger.warning(
            "Demographics live fetch failed (%s); falling back to %s.",
            exc,
            seed_dir / "demographics_seed.json",
        )
        result["collection_meta"] = {
            "collector": "demographics",
            "mode": "fallback",
            "source": seed_data.get("source", "curated_seed"),
            "reason": str(exc),
        }

    return result
