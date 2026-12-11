"""Shock and product/policy/competitor intervention definitions."""

from __future__ import annotations

import copy
from typing import Any

from src.config import RUNLINE_SPEC

AVAILABLE_SHOCKS: dict[str, dict[str, Any]] = {
    "lift_geo_block": {
        "label": "Lift U.S.-only block (enable EU/EEA/UK/CH & international regions)",
        "effects": {"us_only_access": False, "geo_block_multiplier": 0.05},
    },
    "launch_lab_and_compliance_tiers": {
        "label": "Launch Lab, Lab Pro, Compliance, and Enterprise/Campus tiers with SOC 2 & Part 11",
        "effects": {"coming_soon_launched": True, "soc2_part11_multiplier": 0.15},
    },
    "enable_hipaa_baa": {
        "label": "Add HIPAA / PHI coverage and Business Associate Agreements",
        "effects": {"hipaa_phi_supported": True, "hipaa_multiplier": 0.12},
    },
    "ship_docx_and_mobile_offline": {
        "label": "Ship .docx run/notebook export, mobile/tablet bench layout, and offline mode",
        "effects": {
            "docx_run_export": True,
            "mobile_offline_multiplier": 0.18,
            "docx_multiplier": 0.12,
        },
    },
    "tune_justin_and_quantify": {
        "label": "Reduce Justin AI false-positive unpublished/sequence triggers & expand Quantify bundle linking",
        "effects": {"justin_multiplier": 0.30, "quantify_multiplier": 0.25},
    },
    "competitor_price_hike": {
        "label": "Competitor move: GraphPad Prism & Benchling raise seat pricing by 25%",
        "effects": {"competitor_price_pressure_bonus": 0.12},
    },
    "pro_price_drop_12": {
        "label": "Pricing experiment: Individual Pro reduced from $18/mo to $12/mo ($120/yr)",
        "effects": {"pro_price_monthly_usd": 12, "price_appeal_bonus": 0.11},
    },
    "no_signup_interactive_sandbox": {
        "label": "Add <10s no-signup interactive sandbox + pre-loaded protocol/Quantify/RO-Crate templates",
        "effects": {"no_signup_sandbox_ready": True, "sandbox_activation_bonus": 0.14},
    },
    "summer_semester_launch_window": {
        "label": "Launch during academic summer migration sweet spot (May-Aug) vs mid-semester lock",
        "effects": {"season_override": "summer_golive"},
    },
}


def resolve_product_state() -> dict[str, Any]:
    """Return a clean baseline Runline product/policy state dict for simulation."""
    return {
        "spec": copy.deepcopy(RUNLINE_SPEC),
        "pro_price_monthly_usd": RUNLINE_SPEC["plans"]["individual_pro"]["price_monthly_usd"],
        "us_only_access": True,
        "coming_soon_launched": False,
        "hipaa_phi_supported": False,
        "docx_run_export": False,
        "geo_block_multiplier": 1.0,
        "hipaa_multiplier": 1.0,
        "soc2_part11_multiplier": 1.0,
        "mobile_offline_multiplier": 1.0,
        "docx_multiplier": 1.0,
        "quantify_multiplier": 1.0,
        "justin_multiplier": 1.0,
        "competitor_price_pressure_bonus": 0.0,
        "price_appeal_bonus": 0.0,
        "no_signup_sandbox_ready": False,
        "sandbox_activation_bonus": 0.0,
        "season_override": None,
        "active_shocks": [],
    }


def apply_shocks(state: dict[str, Any], shock_names: list[str]) -> dict[str, Any]:
    """Apply one or more named shocks/interventions onto the simulation state."""
    updated = copy.deepcopy(state)
    for name in shock_names:
        if name not in AVAILABLE_SHOCKS:
            raise ValueError(
                f"Unknown shock '{name}'. Available shocks: {', '.join(sorted(AVAILABLE_SHOCKS))}"
            )
        if name in updated["active_shocks"]:
            continue
        effects = AVAILABLE_SHOCKS[name]["effects"]
        for key, val in effects.items():
            updated[key] = val
        updated["active_shocks"].append(name)
    return updated
