"""Deterministic combinatorial & distribution-weighted persona generator."""

from __future__ import annotations

from collections.abc import Iterable, Iterator
import json
import random
from pathlib import Path
from typing import Any

from src.collect import load_resolved_priors
from src.config import DEFAULT_PERSONA_COUNT, DEFAULT_SEED, PERSONAS_DIR, RUNLINE_SPEC
from .names import sample_synthetic_name

ACADEMIC_NON_WORK_CONTEXTS: tuple[str, ...] = (
    "manages tight stipend budgeting and cancels unused SaaS subscriptions monthly",
    "finishes thesis figures and lab notebook entries late at night at a coffee shop",
    "balances teaching assistant office hours with bench runs during the semester",
    "commutes by campus shuttle and reviews protocol PDFs on a personal tablet",
    "deals with spotty basement/cold-room Wi-Fi in an older university building",
    "guards weekend free time fiercely between grant deadlines and paper revisions",
)

INDUSTRY_NON_WORK_CONTEXTS: tuple[str, ...] = (
    "commutes into a biotech corridor and separates corporate laptop work from personal devices",
    "tracks sprint milestones and milestone demos around cross-functional CMC/QA handoffs",
    "guards evening family time after long regulatory audit prep and assay validation cycles",
    "runs marathons and tracks personal habits with quantitative spreadsheets",
    "switches between an IT-locked lab workstation and home office after hours",
    "cooks dinner from scratch and treats SOP batch records with the same exact timing",
)

STATISTICIAN_NON_WORK_CONTEXTS: tuple[str, ...] = (
    "tracks personal running splits and cycling power metrics in clean CSV notebooks",
    "reviews clinical trial SAPs on a quiet morning train commute with coffee",
    "reads Bayesian modeling blogs on weekends and values clean reproducible exports",
    "helps colleagues debug ANOVA and survival curves late before manuscript deadlines",
)

INDUSTRY_INSTITUTIONS = {
    "biotech_startup",
    "pharma_cro",
    "diagnostics_clinical_lab",
    "agtech_food_env_testing_lab",
    "consulting_biostats_analytics_firm",
}
GOV_NONPROFIT_INSTITUTIONS = {
    "government_national_lab",
    "public_health_agency",
    "nonprofit_institute",
}


def _clamp(value: float, low: float = 0.02, high: float = 0.99) -> float:
    return round(max(low, min(high, value)), 3)


def _weighted_choice(rng: random.Random, weights: dict[str, float]) -> str:
    keys = list(weights.keys())
    vals = [max(0.0, float(weights[k])) for k in keys]
    return rng.choices(keys, weights=vals, k=1)[0]


def _region_access_status(region: str) -> str:
    if region.startswith("US-"):
        return "allowed_us"
    if region in ("EU-EEA-Blocked", "UK-CH-Blocked"):
        return "blocked_eu_eea_uk_ch"
    return "unsupported_non_us_international"


def _derive_sector(institution_type: str, career_stage: str) -> str:
    if institution_type in INDUSTRY_INSTITUTIONS or career_stage == "industry_biotech_researcher":
        return "industry"
    if institution_type in GOV_NONPROFIT_INSTITUTIONS:
        return "government_nonprofit"
    return "academic"


def _sample_discipline(
    rng: random.Random,
    *,
    career_stage: str,
    institution_type: str,
    base_weights: dict[str, float],
) -> str:
    if career_stage == "statistician_data_analyst" or institution_type == "consulting_biostats_analytics_firm":
        stats_weights = {
            "biostatistics_data_analysis": 0.56,
            "bioinformatics_genomics": 0.22,
            "translational_clinical_research": 0.16,
            "immunology_assays": 0.03,
            "molecular_cell_biology": 0.03,
        }
        return _weighted_choice(rng, stats_weights)
    if institution_type == "agtech_food_env_testing_lab":
        ag_weights = dict(base_weights)
        ag_weights["microbiology_virology"] *= 1.8
        ag_weights["biochemistry_enzymology"] *= 1.4
        ag_weights["synthetic_biology_bioprocessing"] *= 1.6
        return _weighted_choice(rng, ag_weights)
    if institution_type in ("diagnostics_clinical_lab", "public_health_agency"):
        dx_weights = dict(base_weights)
        dx_weights["translational_clinical_research"] *= 1.8
        dx_weights["microbiology_virology"] *= 1.5
        dx_weights["immunology_assays"] *= 1.4
        return _weighted_choice(rng, dx_weights)
    return _weighted_choice(rng, base_weights)


def _sample_ocean(rng: random.Random, priors: dict[str, list[float]]) -> dict[str, float]:
    mapping = {
        "O": "openness",
        "C": "conscientiousness",
        "E": "extraversion",
        "A": "agreeableness",
        "N": "neuroticism",
    }
    return {
        full: _clamp(rng.gauss(priors[short][0], priors[short][1]), 0.05, 0.98)
        for short, full in mapping.items()
    }


def _sample_workflows(
    rng: random.Random,
    discipline: str,
    career_stage: str,
    sector: str,
    prevalence_map: dict[str, dict[str, float]],
) -> list[str]:
    probs = dict(prevalence_map[discipline])
    if career_stage == "pi_faculty":
        probs["sign_and_lock_certificates"] = min(0.95, probs["sign_and_lock_certificates"] + 0.25)
        probs["analyzer_literature"] = min(0.95, probs["analyzer_literature"] + 0.15)
        probs["bench_timers_execution"] = max(0.10, probs["bench_timers_execution"] - 0.35)
    elif career_stage == "statistician_data_analyst":
        probs["quantify_stats_plotting"] = 0.98
        probs["analyzer_literature"] = min(0.92, probs["analyzer_literature"] + 0.12)
        probs["sign_and_lock_certificates"] = min(0.90, probs["sign_and_lock_certificates"] + 0.18)
        probs["bench_timers_execution"] = 0.06
        probs["protocols"] = min(0.45, probs["protocols"])
    elif career_stage in ("lab_tech_manager", "phd_student", "postdoc"):
        probs["notebook_run_capture"] = min(0.98, probs["notebook_run_capture"] + 0.08)

    if sector == "industry":
        probs["sign_and_lock_certificates"] = min(0.96, probs["sign_and_lock_certificates"] + 0.22)
        probs["protocols"] = min(0.98, probs["protocols"] + 0.06)
        if career_stage != "statistician_data_analyst":
            probs["analyzer_literature"] = max(0.25, probs["analyzer_literature"] - 0.15)
    elif sector == "academic":
        probs["analyzer_literature"] = min(0.96, probs["analyzer_literature"] + 0.10)
        probs["quantify_stats_plotting"] = min(0.96, probs["quantify_stats_plotting"] + 0.05)

    selected = [wf for wf, p in probs.items() if rng.random() < p]
    if not selected:
        top_wf = max(probs.items(), key=lambda item: item[1])[0]
        selected = [top_wf]
    return selected


def _sample_tool_stack_for_sector(
    rng: random.Random,
    tool_stacks: list[dict[str, Any]],
    *,
    sector: str,
    institution_type: str,
    career_stage: str,
) -> dict[str, Any]:
    weights: dict[str, float] = {}
    for idx, item in enumerate(tool_stacks):
        w = float(item["weight"])
        seg = item.get("competitor_segment", "")

        if career_stage == "statistician_data_analyst" or institution_type == "consulting_biostats_analytics_firm":
            if seg == "statistical_workbench":
                w *= 5.6
            elif seg == "general_notes_code":
                w *= 2.8
            elif seg == "office_plus_r":
                w *= 2.1
            elif seg == "ai_literature_stack":
                w *= 1.4
            elif seg in ("prism_hybrid", "enterprise_lims"):
                w *= 1.0
            elif seg in ("dedicated_eln_competitor", "pharma_signals_competitor", "no_specialized_software", "academic_eln_competitor", "open_source_eln_competitor"):
                w *= 0.20
        elif sector == "industry":
            if seg == "dedicated_eln_competitor":
                w *= 10.5 if institution_type == "biotech_startup" else (9.5 if institution_type == "pharma_cro" else 3.2)
            elif seg == "pharma_signals_competitor":
                w *= 20.0 if institution_type == "pharma_cro" else (6.0 if institution_type == "biotech_startup" else 1.8)
            elif seg == "enterprise_lims":
                w *= 26.0 if institution_type == "diagnostics_clinical_lab" else (18.0 if institution_type == "pharma_cro" else 5.5)
            elif seg == "project_eln_competitor":
                w *= 6.5 if institution_type in ("biotech_startup", "pharma_cro", "agtech_food_env_testing_lab") else 4.0
            elif seg in ("academic_eln_competitor", "fair_eln_competitor", "open_source_eln_competitor"):
                w *= 0.30
            elif seg in ("no_specialized_software", "google_workspace_only"):
                w *= 0.22 if institution_type == "pharma_cro" else (1.05 if institution_type == "agtech_food_env_testing_lab" else 0.35)
            elif seg == "office_suite_only":
                w *= 1.45 if institution_type == "agtech_food_env_testing_lab" else (0.70 if institution_type == "biotech_startup" else 0.35)
            elif seg == "prism_hybrid":
                w *= 0.65
            elif seg == "ai_literature_stack":
                w *= 1.15
        elif sector == "academic":
            if institution_type in ("R2_regional_university", "teaching_college", "community_biolab_incubator"):
                if seg in ("no_specialized_software", "office_suite_only", "google_workspace_only"):
                    w *= 1.45
                elif seg == "open_source_eln_competitor":
                    w *= 1.35
                elif seg == "ai_literature_stack":
                    w *= 1.35
                elif seg == "academic_eln_competitor":
                    w *= 0.90
                elif seg in ("dedicated_eln_competitor", "pharma_signals_competitor"):
                    w *= 0.35
                elif seg == "enterprise_lims":
                    w *= 0.15
            else:
                # R1 / medical centers: ~65-72% non-ELN (paper/Word/Excel/Prism/R/code/AI lit), ~28-35% formal ELN (LabArchives, Benchling, eLabFTW, SciNote, RSpace)
                if seg in ("no_specialized_software", "office_suite_only", "google_workspace_only"):
                    w *= 1.05
                elif seg in ("academic_eln_competitor", "fair_eln_competitor", "open_source_eln_competitor"):
                    w *= 1.35
                elif seg == "dedicated_eln_competitor":
                    w *= 1.15
                elif seg in ("project_eln_competitor", "protocols_io_hybrid"):
                    w *= 1.25
                elif seg == "ai_literature_stack":
                    w *= 1.50
                elif seg in ("prism_hybrid", "general_notes_code", "office_plus_r", "statistical_workbench"):
                    w *= 1.05
                elif seg == "pharma_signals_competitor":
                    w *= 0.35
                elif seg == "enterprise_lims":
                    w *= 0.25
        else:  # government_nonprofit
            if seg in ("project_eln_competitor", "fair_eln_competitor", "academic_eln_competitor", "enterprise_lims", "statistical_workbench"):
                w *= 1.85
            elif seg == "office_plus_r":
                w *= 1.35
            elif seg == "dedicated_eln_competitor":
                w *= 1.15
            elif seg == "pharma_signals_competitor":
                w *= 0.35

        weights[str(idx)] = max(0.001, w)
    return tool_stacks[int(_weighted_choice(rng, weights))]


def _sample_gripes(
    rng: random.Random,
    gripe_entries: list[dict[str, Any]],
    *,
    career_stage: str,
    discipline: str,
    sector: str,
    workflows: list[str],
    competitor_segment: str = "",
) -> list[str]:
    is_no_software = competitor_segment in (
        "no_specialized_software",
        "office_suite_only",
        "google_workspace_only",
    )
    weighted: dict[str, float] = {}
    for entry in gripe_entries:
        tag = entry["tag"]
        w = float(entry["weight"])
        if tag == "graphpad_prism_license_cost":
            if is_no_software:
                w *= 0.30
            elif "quantify_stats_plotting" in workflows and (sector == "academic" or career_stage == "statistician_data_analyst"):
                w *= 1.60
            elif sector == "industry":
                w *= 0.65
        if tag == "pi_demands_docx_or_pdf_reports":
            if sector == "academic" or career_stage == "statistician_data_analyst":
                w *= 1.55
            elif sector == "industry":
                w *= 0.40
            if is_no_software:
                w *= 1.40
        if tag == "benchling_seat_creep_and_lock_in":
            if is_no_software or career_stage == "statistician_data_analyst":
                w *= 0.25
            elif sector == "industry":
                w *= 1.95
            elif career_stage in ("lab_tech_manager", "pi_faculty"):
                w *= 1.35
        if tag == "scattered_excel_and_usb_data" and (is_no_software or career_stage == "statistician_data_analyst"):
            w *= 1.80
        if tag == "tool_fatigue_another_subscription":
            if sector == "academic":
                w *= 1.35
            if is_no_software:
                w *= 1.45
        if tag == "ai_ip_leak_and_false_positive_blocks":
            if sector == "industry":
                w *= 1.75
            if discipline in ("bioinformatics_genomics", "synthetic_biology_bioprocessing", "biochemistry_enzymology"):
                w *= 1.35
        if tag == "no_mobile_tablet_at_hood_or_coldroom":
            if career_stage == "statistician_data_analyst":
                w *= 0.20
            elif "bench_timers_execution" in workflows:
                w *= 1.45 if sector == "academic" else 1.10
        if tag == "reproducibility_and_audit_trail_gaps" and (
            sector in ("industry", "government_nonprofit") or career_stage == "statistician_data_analyst"
        ):
            w *= 1.75
        weighted[tag] = w

    chosen: list[str] = []
    pool = dict(weighted)
    count = rng.choice([2, 3])
    for _ in range(count):
        if not pool:
            break
        pick = _weighted_choice(rng, pool)
        chosen.append(pick)
        del pool[pick]
    return chosen


def _compute_runline_feature_interests(
    rng: random.Random,
    *,
    workflows: list[str],
    career_stage: str,
    sector: str,
    institution_type: str,
    ocean: dict[str, float],
    competitor_segment: str,
) -> dict[str, Any]:
    """Model explicit persona affinity toward Runline's core feature pillars."""
    wf_set = set(workflows)
    is_stats = career_stage == "statistician_data_analyst" or institution_type == "consulting_biostats_analytics_firm"
    is_no_software = competitor_segment in ("no_specialized_software", "office_suite_only", "google_workspace_only")

    scores = {
        "protocols_library_and_versioning": _clamp((0.68 if "protocols" in wf_set else 0.22) + (0.12 if is_no_software else 0.0) + rng.uniform(-0.10, 0.14)),
        "bench_timers_and_live_execution": _clamp((0.72 if "bench_timers_execution" in wf_set else 0.12) + (0.10 if institution_type == "community_biolab_incubator" else 0.0) + rng.uniform(-0.10, 0.14)),
        "notebook_run_capture": _clamp((0.74 if "notebook_run_capture" in wf_set else 0.30) + 0.10 * ocean["conscientiousness"] + rng.uniform(-0.08, 0.12)),
        "sign_and_lock_run_certificates": _clamp((0.70 if "sign_and_lock_certificates" in wf_set else 0.32) + (0.14 if sector == "industry" or is_stats else 0.0) + rng.uniform(-0.08, 0.12)),
        "analyzer_literature_synthesis": _clamp((0.68 if "analyzer_literature" in wf_set else 0.26) + (0.12 if sector == "academic" or is_stats else 0.0) + rng.uniform(-0.08, 0.14)),
        "quantify_stats_and_plotting": _clamp((0.78 if "quantify_stats_plotting" in wf_set else 0.28) + (0.16 if is_stats else 0.0) + rng.uniform(-0.08, 0.12)),
        "diagnostics_assay_troubleshooting": _clamp((0.66 if "diagnostics_troubleshooting" in wf_set else 0.20) + rng.uniform(-0.10, 0.14)),
        "justin_ai_assistant": _clamp((0.62 if "justin_ai" in wf_set else 0.24) + (0.12 * ocean["openness"]) - (0.14 if sector == "industry" else 0.0) + rng.uniform(-0.10, 0.14)),
        "open_verifiable_exports": _clamp(0.48 + 0.26 * ocean["openness"] + 0.16 * ocean["conscientiousness"] + (0.08 if is_stats or sector == "academic" else 0.0) + rng.uniform(-0.08, 0.10)),
    }
    ranked = [k for k, _ in sorted(scores.items(), key=lambda item: -item[1])]
    top3 = ranked[:3]
    appeal = round(sum(scores[k] for k in top3) / 3.0, 3)
    return {
        "primary_hook_features": top3,
        "feature_interest_scores": scores,
        "feature_driven_appeal": appeal,
    }


def _compute_policy_sensitivities(
    rng: random.Random,
    *,
    region_access_status: str,
    career_stage: str,
    institution_type: str,
    sector: str,
    discipline: str,
    workflows: list[str],
    gripes: list[str],
    non_work_context: str,
) -> dict[str, float]:
    geo_block = 1.0 if region_access_status == "blocked_eu_eea_uk_ch" else (
        0.85 if region_access_status == "unsupported_non_us_international" else 0.05
    )

    hipaa_phi = 0.08
    if discipline == "translational_clinical_research" or institution_type in ("medical_center", "diagnostics_clinical_lab", "public_health_agency"):
        hipaa_phi = _clamp(0.70 + rng.uniform(-0.12, 0.24))
    elif sector == "industry" and discipline == "immunology_assays":
        hipaa_phi = _clamp(0.45 + rng.uniform(-0.10, 0.25))

    if sector == "industry":
        base_soc2 = {
            "pharma_cro": 0.86,
            "diagnostics_clinical_lab": 0.82,
            "biotech_startup": 0.70,
            "agtech_food_env_testing_lab": 0.62,
            "consulting_biostats_analytics_firm": 0.68,
        }.get(institution_type, 0.72)
        soc2_gxp = _clamp(base_soc2 + rng.uniform(-0.10, 0.13))
    elif sector == "government_nonprofit":
        soc2_gxp = _clamp(0.52 + rng.uniform(-0.12, 0.18))
    else:
        base_acad_soc2 = 0.34 if career_stage in ("core_facility_lead", "pi_faculty") else 0.14
        soc2_gxp = _clamp(base_acad_soc2 + rng.uniform(-0.08, 0.14))

    if career_stage == "statistician_data_analyst":
        mobile_offline = _clamp(0.18 + rng.uniform(-0.08, 0.14))
    else:
        mobile_offline = 0.24 if sector == "academic" else 0.18
        if "bench_timers_execution" in workflows or "no_mobile_tablet_at_hood_or_coldroom" in gripes:
            mobile_offline = _clamp((0.70 if sector == "academic" else 0.52) + rng.uniform(-0.12, 0.20))
        if "Wi-Fi" in non_work_context or "tablet" in non_work_context:
            mobile_offline = _clamp(mobile_offline + 0.16)

    if sector == "academic" or career_stage == "statistician_data_analyst":
        docx_gap = _clamp(0.64 + (0.14 if "pi_demands_docx_or_pdf_reports" in gripes else 0.0) + rng.uniform(-0.14, 0.18))
    elif sector == "industry":
        docx_gap = _clamp(0.26 + (0.14 if "pi_demands_docx_or_pdf_reports" in gripes else 0.0) + rng.uniform(-0.10, 0.14))
    else:
        docx_gap = _clamp(0.45 + rng.uniform(-0.12, 0.18))

    quantify_limit = 0.22
    if "quantify_stats_plotting" in workflows:
        base_q = 0.72 if career_stage == "statistician_data_analyst" else (0.56 if sector == "academic" else 0.44)
        quantify_limit = _clamp(base_q + rng.uniform(-0.12, 0.20))

    if sector == "industry":
        justin_trigger = _clamp(0.72 + rng.uniform(-0.10, 0.20))
    else:
        justin_trigger = 0.22
        if "justin_ai" in workflows or "ai_ip_leak_and_false_positive_blocks" in gripes:
            justin_trigger = _clamp(0.54 + rng.uniform(-0.12, 0.22))
        if discipline in ("bioinformatics_genomics", "biochemistry_enzymology", "synthetic_biology_bioprocessing"):
            justin_trigger = _clamp(justin_trigger + 0.12)

    return {
        "geo_block_impact": round(geo_block, 3),
        "hipaa_phi_blocker": round(hipaa_phi, 3),
        "soc2_part11_gxp_blocker": round(soc2_gxp, 3),
        "desktop_no_mobile_offline_friction": round(mobile_offline, 3),
        "docx_export_gap_friction": round(docx_gap, 3),
        "quantify_bundle_limit_friction": round(quantify_limit, 3),
        "justin_sensitive_trigger_friction": round(justin_trigger, 3),
    }


def _compute_pricing_and_posture(
    rng: random.Random,
    *,
    career_stage: str,
    institution_type: str,
    sector: str,
    ocean: dict[str, float],
    risk_tolerance: float,
    policy: dict[str, float],
    tool_stack: dict[str, Any],
    switching_friction: float,
    feature_interests: dict[str, Any],
) -> tuple[dict[str, Any], dict[str, Any]]:
    base_spend = 0
    if "Prism" in tool_stack["stats"] or "JMP" in tool_stack["stats"] or "SAS" in tool_stack["stats"] or "OriginPro" in tool_stack["stats"] or "SPSS" in tool_stack["stats"]:
        base_spend += rng.randint(15, 45)
    if "Benchling" in tool_stack["eln"] or "LabArchives" in tool_stack["eln"] or "SciNote" in tool_stack["eln"] or "RSpace" in tool_stack["eln"]:
        base_spend += rng.randint(15, 65) if sector == "industry" else rng.randint(0, 22)
    if "Signals" in tool_stack["eln"]:
        base_spend += rng.randint(85, 130)
    if "Elicit" in tool_stack["refs"] or "SciSpace" in tool_stack["refs"]:
        base_spend += rng.randint(12, 49)
    if "LIMS" in tool_stack["eln"]:
        base_spend += rng.randint(40, 120)

    wtp_base = {
        "undergrad": 4.0,
        "phd_student": 10.0,
        "postdoc": 14.0,
        "lab_tech_manager": 19.0,
        "staff_scientist": 24.0,
        "pi_faculty": 26.0,
        "core_facility_lead": 28.0,
        "industry_biotech_researcher": 38.0,
        "statistician_data_analyst": 26.0,
    }[career_stage]
    if sector == "industry":
        wtp_base += 14.0 if institution_type in ("pharma_cro", "consulting_biostats_analytics_firm") else 10.0
    elif institution_type == "community_biolab_incubator":
        wtp_base = max(8.0, wtp_base - 6.0)
    elif sector == "government_nonprofit":
        wtp_base += 4.0

    comp_seg = tool_stack.get("competitor_segment", "")
    if comp_seg in ("no_specialized_software", "office_suite_only", "google_workspace_only"):
        wtp_base = max(0.0, wtp_base - (5.0 if sector == "academic" else 3.0))
    wtp = round(max(0.0, wtp_base + rng.gauss(0.0, 7.0)), 2)

    team_prob = 0.78 if sector == "industry" else (0.52 if sector == "government_nonprofit" else 0.32)
    if institution_type in ("community_biolab_incubator", "consulting_biostats_analytics_firm"):
        team_prob *= 0.6
    needs_team_tier = (
        (sector == "industry" or career_stage in ("pi_faculty", "core_facility_lead", "lab_tech_manager"))
        and rng.random() < team_prob
    )
    coming_soon_interest: list[str] = []
    if needs_team_tier:
        if policy["soc2_part11_gxp_blocker"] > 0.65:
            coming_soon_interest.append("Compliance")
        if sector == "academic":
            coming_soon_interest.append(rng.choice(["Lab", "Enterprise / Campus"]))
        else:
            coming_soon_interest.append(rng.choice(["Lab", "Lab Pro"]))

    if policy["geo_block_impact"] >= 0.8:
        preferred_plan = "blocked_region_waitlist"
    elif needs_team_tier and (sector == "industry" or policy["soc2_part11_gxp_blocker"] > 0.68):
        preferred_plan = "waiting_for_lab_or_compliance_tier"
    elif wtp >= 18.0 and (base_spend >= 15 or risk_tolerance >= 0.48 or feature_interests["feature_driven_appeal"] >= 0.75):
        preferred_plan = "individual_pro_annual" if wtp >= 24.0 else "individual_pro_monthly"
    else:
        preferred_plan = "community_free"

    credit_concern = "high" if (sector == "academic" and wtp < 15.0 and ocean["conscientiousness"] > 0.7) else (
        "medium" if preferred_plan == "community_free" else "low"
    )
    trial_appeal = _clamp(
        (0.68 if sector == "academic" else 0.50)
        + 0.20 * risk_tolerance
        + 0.12 * feature_interests["feature_driven_appeal"]
        - 0.20 * switching_friction
        + rng.uniform(-0.08, 0.08)
    )

    pricing_sensitivity = {
        "preferred_plan": preferred_plan,
        "willingness_to_pay_usd_mo": wtp,
        "current_estimated_tool_spend_usd_mo": base_spend,
        "trial_7d_no_card_appeal": trial_appeal,
        "credit_cap_concern": credit_concern,
        "blocked_by_coming_soon_tiers": coming_soon_interest,
    }

    open_format_priority = _clamp(
        (0.46 if sector == "academic" or career_stage == "statistician_data_analyst" else 0.34)
        + 0.30 * ocean["openness"]
        + 0.18 * ocean["conscientiousness"]
        + rng.uniform(-0.10, 0.10)
    )
    repro_weight = _clamp(0.46 + 0.38 * ocean["conscientiousness"] + rng.uniform(-0.10, 0.10))

    max_blocker = max(
        policy["geo_block_impact"],
        policy["hipaa_phi_blocker"],
        policy["soc2_part11_gxp_blocker"],
    )
    if policy["geo_block_impact"] >= 0.8 or policy["hipaa_phi_blocker"] >= 0.78 or policy["soc2_part11_gxp_blocker"] >= 0.82:
        stance = "blocked_or_bounce"
    elif (open_format_priority >= 0.70 or feature_interests["feature_driven_appeal"] >= 0.78) and switching_friction < 0.58 and max_blocker < 0.65:
        stance = "champion"
    elif needs_team_tier or switching_friction >= 0.62:
        stance = "cautious_waitlist"
    else:
        stance = "curious_evaluator"

    standard_posture = {
        "open_format_priority": open_format_priority,
        "reproducibility_weight": repro_weight,
        "cares_about_ro_crate_bagit_certs": open_format_priority >= 0.60,
        "baseline_adoption_stance": stance,
    }
    return pricing_sensitivity, standard_posture


def _build_voice_profile(
    rng: random.Random,
    *,
    tones: list[str],
    career_stage: str,
    discipline: str,
    sector: str,
    institution_type: str,
    gripes: list[str],
    policy: dict[str, float],
    standard_posture: dict[str, Any],
    non_work_context: str,
    feature_interests: dict[str, Any],
    competitor_segment: str = "",
) -> dict[str, str]:
    tone = rng.choice(tones)
    is_no_software = competitor_segment in (
        "no_specialized_software",
        "office_suite_only",
        "google_workspace_only",
    )
    hooks = ", ".join(h.replace("_", " ") for h in feature_interests["primary_hook_features"][:2])
    if policy["geo_block_impact"] >= 0.8:
        quote = (
            f"As a {sector} {career_stage.replace('_', ' ')} at a {institution_type.replace('_', ' ')}, "
            f"Runline's {hooks} look promising, but U.S.-only access blocks us before signup."
        )
    elif policy["hipaa_phi_blocker"] >= 0.72:
        quote = (
            f"We handle patient-linked biomarkers; without HIPAA/PHI coverage or BAA, "
            f"we cannot put active runs in Runline yet despite wanting {hooks}."
        )
    elif sector == "industry" and policy["soc2_part11_gxp_blocker"] >= 0.72:
        quote = (
            f"Our team spends heavily on legacy stacks and $18/mo is cheap, but QA/InfoSec require "
            f"SOC 2, 21 CFR Part 11, IP-isolated AI, and Lab/Compliance tiers before we adopt {hooks}."
        )
    elif career_stage == "statistician_data_analyst":
        quote = (
            f"As a statistician at a {institution_type.replace('_', ' ')}, {hooks} drew me to Runline—"
            f"pairing Quantify plotting/exports with Sign & Lock provenance beats ad-hoc Prism and CSV folders."
        )
    elif feature_interests["feature_driven_appeal"] >= 0.76 and standard_posture["baseline_adoption_stance"] == "champion":
        quote = (
            f"I'm evaluating Runline specifically for {hooks}—having bench capture, stats, and "
            f"verifiable RO-Crate/BagIt exports in one workspace fits how I work (and I {non_work_context})."
        )
    elif is_no_software and standard_posture["baseline_adoption_stance"] != "champion":
        quote = (
            f"At our {institution_type.replace('_', ' ')}, we just use paper, Excel, Word, or Google Docs—"
            f"Runline's $0 Community tier and {hooks} look useful if .docx export arrives, though $18/mo is tight."
        )
    else:
        top_gripe = gripes[0].replace("_", " ") if gripes else "tool switching friction"
        quote = (
            f"I'm drawn to Runline's {hooks}, though my main friction is {top_gripe}; "
            f"the 7-day no-card Pro trial makes it easy to test against our current workflow."
        )
    return {"tone": tone, "signature_quote": quote}


def iter_personas(
    count: int = DEFAULT_PERSONA_COUNT,
    *,
    seed: int = DEFAULT_SEED,
    priors: dict[str, Any] | None = None,
) -> Iterator[dict[str, Any]]:
    """Deterministically yield `count` unique, research-grounded personas in O(1) memory."""
    if count < 1:
        raise ValueError("Persona count must be >= 1")

    resolved = priors if priors is not None else load_resolved_priors()
    demo = resolved["demographics"]
    schol = resolved["scholarly"]
    behav = resolved["behavioral"]

    rng = random.Random(seed)
    id_width = max(4, len(str(count)))

    provenance_source = {
        "seed": seed,
        "demographics_mode": demo.get("collection_meta", {}).get("mode", "seed"),
        "scholarly_mode": schol.get("collection_meta", {}).get("mode", "seed"),
        "behavioral_mode": behav.get("collection_meta", {}).get("mode", "seed"),
        "runline_url": RUNLINE_SPEC["url"],
    }

    for i in range(1, count + 1):
        career_stage = _weighted_choice(rng, demo["career_stage_weights"])
        region = _weighted_choice(rng, demo["region_weights"])
        access_status = _region_access_status(region)
        min_age, max_age = demo["age_ranges_by_career_stage"][career_stage]
        age = rng.randint(min_age, max_age)
        education = _weighted_choice(rng, demo["education_weights_by_career_stage"][career_stage])
        institution = _weighted_choice(rng, schol["institution_weights_by_career_stage"][career_stage])
        sector = _derive_sector(institution, career_stage)
        discipline = _sample_discipline(
            rng,
            career_stage=career_stage,
            institution_type=institution,
            base_weights=schol["discipline_weights"],
        )

        if career_stage == "statistician_data_analyst":
            non_work_pool = list(STATISTICIAN_NON_WORK_CONTEXTS) + demo["non_work_contexts"][-6:]
        elif sector == "industry":
            non_work_pool = list(INDUSTRY_NON_WORK_CONTEXTS) + demo["non_work_contexts"][-8:]
        else:
            non_work_pool = list(ACADEMIC_NON_WORK_CONTEXTS) + demo["non_work_contexts"]
        non_work = rng.choice(non_work_pool)

        ocean = _sample_ocean(rng, behav["ocean_priors_by_career_stage"][career_stage])
        risk_tolerance = _clamp(
            0.55 * ocean["openness"] + 0.35 * (1.0 - ocean["neuroticism"]) + rng.uniform(-0.10, 0.10)
        )

        workflows = _sample_workflows(
            rng,
            discipline,
            career_stage,
            sector,
            schol["workflow_prevalence_by_discipline"],
        )
        tool_stack = _sample_tool_stack_for_sector(
            rng,
            behav["current_tool_stacks"],
            sector=sector,
            institution_type=institution,
            career_stage=career_stage,
        )
        comp_seg = tool_stack.get("competitor_segment", "unknown")
        gripes = _sample_gripes(
            rng,
            behav["community_gripe_tags"],
            career_stage=career_stage,
            discipline=discipline,
            sector=sector,
            workflows=workflows,
            competitor_segment=comp_seg,
        )
        feature_interests = _compute_runline_feature_interests(
            rng,
            workflows=workflows,
            career_stage=career_stage,
            sector=sector,
            institution_type=institution,
            ocean=ocean,
            competitor_segment=comp_seg,
        )
        switching_friction = _clamp(
            0.34
            + (0.24 if "Benchling" in tool_stack["eln"] or "LIMS" in tool_stack["eln"] else 0.0)
            + (0.08 if sector == "industry" else 0.0)
            - (0.07 if comp_seg in ("no_specialized_software", "office_suite_only", "google_workspace_only") else 0.0)
            + (0.14 if career_stage in ("pi_faculty", "core_facility_lead", "industry_biotech_researcher") else 0.0)
            + (0.10 * ocean["conscientiousness"])
            - (0.15 * risk_tolerance)
            + rng.uniform(-0.08, 0.08)
        )

        policy = _compute_policy_sensitivities(
            rng,
            region_access_status=access_status,
            career_stage=career_stage,
            institution_type=institution,
            sector=sector,
            discipline=discipline,
            workflows=workflows,
            gripes=gripes,
            non_work_context=non_work,
        )
        pricing_sensitivity, standard_posture = _compute_pricing_and_posture(
            rng,
            career_stage=career_stage,
            institution_type=institution,
            sector=sector,
            ocean=ocean,
            risk_tolerance=risk_tolerance,
            policy=policy,
            tool_stack=tool_stack,
            switching_friction=switching_friction,
            feature_interests=feature_interests,
        )
        voice_profile = _build_voice_profile(
            rng,
            tones=behav["voice_tones"],
            career_stage=career_stage,
            discipline=discipline,
            sector=sector,
            institution_type=institution,
            gripes=gripes,
            policy=policy,
            standard_posture=standard_posture,
            non_work_context=non_work,
            feature_interests=feature_interests,
            competitor_segment=comp_seg,
        )

        yield {
            "id": f"RLP-{i:0{id_width}d}",
            "name": sample_synthetic_name(rng),
            "age": age,
            "location_region": region,
            "region_access_status": access_status,
            "education_level": education,
            "career_stage": career_stage,
            "institution_type": institution,
            "sector": sector,
            "non_work_context": non_work,
            "discipline": discipline,
            "primary_workflows": workflows,
            "runline_feature_interests": feature_interests,
            "current_tools": {
                "eln": tool_stack["eln"],
                "stats": tool_stack["stats"],
                "refs": tool_stack["refs"],
                "competitor_segment": comp_seg,
            },
            "behavioral_gripes": gripes,
            "competitor_switching_friction": switching_friction,
            "personality_ocean": ocean,
            "risk_tolerance": risk_tolerance,
            "pricing_sensitivity": pricing_sensitivity,
            "policy_sensitivities": policy,
            "standard_setting_posture": standard_posture,
            "voice_profile": voice_profile,
            "provenance_source": provenance_source,
        }


def generate_personas(
    count: int = DEFAULT_PERSONA_COUNT,
    *,
    seed: int = DEFAULT_SEED,
    priors: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """Deterministically generate `count` unique, research-grounded personas."""
    return list(iter_personas(count=count, seed=seed, priors=priors))


def write_personas_jsonl(
    personas: Iterable[dict[str, Any]],
    output_path: Path = PERSONAS_DIR / "personas.jsonl",
) -> Path:
    """Write personas (list or streaming iterable) to a UTF-8 JSONL file."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8", buffering=1024 * 1024) as fh:
        for persona in personas:
            fh.write(json.dumps(persona, ensure_ascii=False, separators=(",", ":")))
            fh.write("\n")
    return output_path


def stream_personas_jsonl(
    count: int = DEFAULT_PERSONA_COUNT,
    *,
    seed: int = DEFAULT_SEED,
    output_path: Path = PERSONAS_DIR / "personas.jsonl",
    priors: dict[str, Any] | None = None,
) -> Path:
    """Stream `count` personas directly to JSONL with constant memory."""
    return write_personas_jsonl(iter_personas(count=count, seed=seed, priors=priors), output_path)


def iter_personas_jsonl(
    input_path: Path = PERSONAS_DIR / "personas.jsonl",
) -> Iterator[dict[str, Any]]:
    """Stream personas line-by-line from a UTF-8 JSONL file."""
    with input_path.open("r", encoding="utf-8") as fh:
        for line in fh:
            stripped = line.strip()
            if stripped:
                yield json.loads(stripped)


def load_personas_jsonl(input_path: Path = PERSONAS_DIR / "personas.jsonl") -> list[dict[str, Any]]:
    """Read all personas from a UTF-8 JSONL file into memory."""
    return list(iter_personas_jsonl(input_path))
