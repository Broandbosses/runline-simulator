"""Configuration and Runline product/policy specification for runline-simulator.

Strictly isolated from proprietary Runline code and production budgets.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
SEEDS_DIR = DATA_DIR / "seeds"
RAW_DIR = DATA_DIR / "raw"
CACHE_DIR = DATA_DIR / "cache"
PERSONAS_DIR = DATA_DIR / "personas"
RUNS_DIR = DATA_DIR / "runs"

DEFAULT_PERSONA_COUNT = 100000
DEFAULT_SEED = 42

# Publicly documented Runline (runline.space) product, pricing, and policy posture
RUNLINE_SPEC: dict[str, Any] = {
    "product_name": "Runline",
    "url": "https://runline.space",
    "plans": {
        "community": {
            "price_monthly_usd": 0,
            "price_annual_usd": 0,
            "ai_credits_monthly": 100,
            "storage_gb": 2,
            "available": True,
        },
        "individual_pro": {
            "price_monthly_usd": 18,
            "price_annual_usd": 180,
            "trial_days": 7,
            "trial_requires_card": False,
            "ai_credits_monthly": 2000,
            "storage_gb": 50,
            "available": True,
        },
        "coming_soon_tiers": ["Lab", "Compliance", "Lab Pro", "Enterprise / Campus"],
    },
    "policy_and_limitations": {
        "us_only_access": True,
        "blocked_regions": ["EU", "EEA", "UK", "CH"],
        "hipaa_phi_supported": False,
        "soc2_certified": False,
        "cfr_21_part_11_gxp_validated": False,
        "desktop_browser_only": True,
        "mobile_layout": False,
        "offline_mode": False,
        "docx_run_export": False,
        "quantify_bundle_linking_server_limits": True,
        "justin_sensitive_data_blocking": [
            "nucleotide_or_protein_sequences",
            "chemical_or_molecular_structures",
            "patient_or_phi_terms",
            "unpublished_data_triggers",
        ],
    },
    "open_standards_and_provenance": [
        "runline-export v1",
        "RO-Crate",
        "BagIt manifests",
        "Run Certificates (Sign & Lock)",
        "Tamper-evident audit trails",
    ],
    "core_workflows": [
        "protocols",
        "bench_timers_execution",
        "notebook_run_capture",
        "sign_and_lock_certificates",
        "analyzer_literature",
        "quantify_stats_plotting",
        "diagnostics_troubleshooting",
        "justin_ai",
    ],
}

REQUIRED_PERSONA_FIELDS: tuple[str, ...] = (
    "id",
    "name",
    "age",
    "location_region",
    "region_access_status",
    "education_level",
    "career_stage",
    "institution_type",
    "sector",
    "non_work_context",
    "discipline",
    "primary_workflows",
    "runline_feature_interests",
    "current_tools",
    "behavioral_gripes",
    "competitor_switching_friction",
    "personality_ocean",
    "risk_tolerance",
    "pricing_sensitivity",
    "policy_sensitivities",
    "standard_setting_posture",
    "voice_profile",
    "provenance_source",
)
