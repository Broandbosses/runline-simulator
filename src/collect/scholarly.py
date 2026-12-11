"""Scholarly metadata & scientific tool footprint collector.

Queries:
1. OpenAlex public API: discipline work counts (2022-2026) and institution types.
2. PubMed Central (PMC E-utilities): empirical mentions of competing tools in
   published biomedical papers (GraphPad Prism, Benchling, RStudio, Zotero,
   EndNote, Microsoft Excel, ImageJ, LabArchives).
3. Zenodo REST API: empirical open-science format/repository deposits (RO-Crate,
   BagIt, FAIR data).

Falls back cleanly to data/seeds/scholarly_seed.json when offline or rate-limited.
"""

from __future__ import annotations

import logging
import os
import urllib.parse
from pathlib import Path
from typing import Any

from src.config import RAW_DIR, SEEDS_DIR
from .http_utils import fetch_json, load_json_file, normalize_weights, write_json_file

logger = logging.getLogger(__name__)

DISCIPLINE_SEARCH_TERMS: dict[str, str] = {
    "molecular_cell_biology": "molecular cell biology CRISPR assay",
    "biochemistry_enzymology": "biochemistry enzyme kinetics protein purification",
    "microbiology_virology": "microbiology bacterial culture assay PCR",
    "immunology_assays": "immunology flow cytometry ELISA assay",
    "bioinformatics_genomics": "bioinformatics RNA-seq genomics pipeline",
    "biostatistics_data_analysis": "biostatistics survival analysis ANOVA regression",
    "translational_clinical_research": "translational clinical biomarker assay",
    "synthetic_biology_bioprocessing": "synthetic biology fermentation bioprocess",
}

PMC_TOOL_QUERIES: dict[str, str] = {
    "graphpad_prism": '"GraphPad Prism"',
    "microsoft_excel": '"Microsoft Excel"',
    "rstudio": '"RStudio"',
    "imagej_fiji": '"ImageJ"',
    "zotero": '"Zotero"',
    "endnote": '"EndNote"',
    "benchling": '"Benchling"',
    "labarchives": '"LabArchives"',
}

ZENODO_FORMAT_QUERIES: dict[str, str] = {
    "ro_crate": "RO-Crate",
    "bagit": "BagIt",
    "fair_data": "FAIR data",
}


def _collect_pmc_tool_mentions() -> dict[str, int]:
    counts: dict[str, int] = {}
    for tool_key, term in PMC_TOOL_QUERIES.items():
        params = urllib.parse.urlencode(
            {"db": "pmc", "term": term, "retmode": "json", "retmax": "0"}
        )
        url = f"https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi?{params}"
        data = fetch_json(url, timeout=10.0)
        counts[tool_key] = int(data.get("esearchresult", {}).get("count", 0))
    return counts


def _collect_zenodo_open_formats() -> dict[str, int]:
    counts: dict[str, int] = {}
    for fmt_key, query in ZENODO_FORMAT_QUERIES.items():
        params = urllib.parse.urlencode({"q": query, "size": "1"})
        url = f"https://zenodo.org/api/records?{params}"
        data = fetch_json(url, timeout=10.0)
        counts[fmt_key] = int(data.get("hits", {}).get("total", 0))
    return counts


def collect_scholarly(
    *,
    live: bool = True,
    raw_dir: Path = RAW_DIR,
    seed_dir: Path = SEEDS_DIR,
) -> dict[str, Any]:
    """Collect discipline, institution, tool-mention & open-format activity from scholarly APIs."""
    seed_data = load_json_file(seed_dir / "scholarly_seed.json")
    result = dict(seed_data)
    result["collection_meta"] = {
        "collector": "scholarly",
        "mode": "fallback",
        "source": seed_data.get("source", "curated_seed"),
        "reason": "live_disabled" if not live else "not_attempted",
    }

    if not live:
        return result

    mailto = os.environ.get("OPENALEX_MAILTO", "").strip()
    counts: dict[str, int] = {}

    try:
        for discipline, query in DISCIPLINE_SEARCH_TERMS.items():
            params: dict[str, str] = {
                "search": query,
                "filter": "publication_year:2022-2026",
                "per-page": "1",
            }
            if mailto:
                params["mailto"] = mailto
            url = f"https://api.openalex.org/works?{urllib.parse.urlencode(params)}"
            data = fetch_json(url, timeout=10.0)
            total = int(data.get("meta", {}).get("count", 0))
            counts[discipline] = max(total, 1)

        inst_params: dict[str, str] = {
            "search": "biology assay protocol",
            "filter": "publication_year:2022-2026",
            "group_by": "authorships.institutions.type",
        }
        if mailto:
            inst_params["mailto"] = mailto
        inst_url = f"https://api.openalex.org/works?{urllib.parse.urlencode(inst_params)}"
        inst_data = fetch_json(inst_url, timeout=10.0)
        inst_counts = {
            str(g.get("key_display_name") or g.get("key")).lower(): int(g.get("count", 0))
            for g in inst_data.get("group_by", [])
            if g.get("key")
        }

        pmc_tool_counts: dict[str, int] = {}
        try:
            pmc_tool_counts = _collect_pmc_tool_mentions()
        except Exception as pmc_exc:
            logger.warning("PMC tool count query failed (%s); continuing.", pmc_exc)

        zenodo_counts: dict[str, int] = {}
        try:
            zenodo_counts = _collect_zenodo_open_formats()
        except Exception as zen_exc:
            logger.warning("Zenodo open-format query failed (%s); continuing.", zen_exc)

        dampened = {k: (v ** 0.5) for k, v in counts.items()}
        emp_weights = normalize_weights(dampened)
        seed_weights = seed_data["discipline_weights"]
        blended = {
            k: round(0.5 * emp_weights[k] + 0.5 * seed_weights[k], 6)
            for k in seed_weights
        }

        summary = {
            "openalex_work_counts_2022_2026": counts,
            "openalex_institution_type_counts": inst_counts,
            "pmc_tool_mention_counts": pmc_tool_counts,
            "zenodo_open_format_deposits": zenodo_counts,
            "blended_discipline_weights": normalize_weights(blended),
        }
        write_json_file(raw_dir / "openalex_summary.json", summary)
        result["discipline_weights"] = summary["blended_discipline_weights"]
        result["collection_meta"] = {
            "collector": "scholarly",
            "mode": "live",
            "source": "openalex + pmc_eutils + zenodo + scholarly_seed",
            "disciplines_queried": len(counts),
            "institution_types_observed": len(inst_counts),
            "pmc_tools_queried": len(pmc_tool_counts),
            "zenodo_formats_queried": len(zenodo_counts),
            "raw_summary_path": str((raw_dir / "openalex_summary.json").as_posix()),
        }
        logger.info(
            "Scholarly collector succeeded live (%d disciplines, %d PMC tools, %d Zenodo formats).",
            len(counts),
            len(pmc_tool_counts),
            len(zenodo_counts),
        )
    except Exception as exc:
        logger.warning(
            "Scholarly live fetch failed (%s); falling back to %s.",
            exc,
            seed_dir / "scholarly_seed.json",
        )
        result["collection_meta"] = {
            "collector": "scholarly",
            "mode": "fallback",
            "source": seed_data.get("source", "curated_seed"),
            "reason": str(exc),
        }

    return result
