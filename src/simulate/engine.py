"""MiroFish / OASIS-inspired multi-round simulation engine with anti-crowd-bias mechanics.

Key realism mechanisms:
1. belief_inertia & status-quo retention: Agents have heterogeneous inertia derived
   from switching friction, OCEAN traits, and career stage, damping round-to-round
   opinion swings and requiring sustained evidence or hysteresis margins before
   flipping stances.
2. Lab/team cluster contagion & PI/IT vetoes: Personas are grouped into realistic
   research labs / industry teams sharing institution, discipline, and region.
   PI/lead endorsement lifts lab trainees, while PI (.docx/inertia) or industry
   InfoSec/QA (SOC 2 / Part 11 / Coming soon) vetoes constrain bottom-up adoption.
3. Hard blockers vs. tolerable friction: Non-negotiable Runline constraints
   (EU/EEA/UK/CH geo-block, HIPAA/PHI without BAA, SOC 2 / 21 CFR Part 11 / GxP,
   and mandatory "Coming soon" Lab/Compliance team tiers) trigger immediate hard
   blocks/exits, separate from tolerable workflow/pricing friction.
4. Usage-driven AI credit wall & Justin triggers: Community ($0/mo, 100 AI credits)
   users burn credits across active rounds and react when hitting the 100-credit cap
   (upgrade to Pro if affordable, else credit-cap friction) or Justin triggers.
5. Realistic participation choices (`lurk`/`read`/`post`/`exit`) & multi-wave
   roadmap shock scheduling (`shock_schedule`) + multi-seed ensembles.
"""

from __future__ import annotations

import random
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from typing import Any

from src.config import DEFAULT_SEED
from .interventions import apply_shocks, resolve_product_state
from .market import DEFAULT_MARKET_PROFILE, DEFAULT_SEASON, compute_market_launch_funnel
from .seed_brief import parse_seed_brief
from .social_feed import SocialNetwork


@dataclass
class AgentMemory:
    """Compact rolling state for a simulated researcher persona."""

    persona_id: str
    opinion_score: float
    standard_belief: float
    belief_inertia: float
    signup_intent: str
    pro_conversion_intent: bool
    evaluated_tier: str
    cluster_id: str | None = None
    exposures: int = 0
    consecutive_positive_exposures: int = 0
    stance_flips: int = 0
    exited: bool = False
    cumulative_ai_credits_used: int = 0
    hit_credit_wall: bool = False
    credit_wall_upgraded: bool = False
    justin_false_positive_events: int = 0
    recent_reactions: list[str] = field(default_factory=list)
    last_seen_feed: list[str] = field(default_factory=list)

    def push_reaction(self, summary: str) -> None:
        self.recent_reactions.append(summary)
        if len(self.recent_reactions) > 3:
            self.recent_reactions.pop(0)

    def push_feed_note(self, note: str) -> None:
        self.last_seen_feed.append(note)
        if len(self.last_seen_feed) > 2:
            self.last_seen_feed.pop(0)


def compute_belief_inertia(persona: dict[str, Any]) -> float:
    """Compute status-quo belief inertia in [0.42, 0.94] from traits & switching cost."""
    ocean = persona["personality_ocean"]
    switching = float(persona["competitor_switching_friction"])
    risk = float(persona["risk_tolerance"])
    stage_bonus = (
        0.08
        if persona["career_stage"] in ("pi_faculty", "core_facility_lead", "industry_biotech_researcher")
        else (0.04 if persona["career_stage"] in ("staff_scientist", "lab_tech_manager") else 0.0)
    )
    raw = (
        0.38
        + 0.26 * switching
        + 0.16 * ocean["conscientiousness"]
        + 0.12 * (1.0 - ocean["openness"])
        + 0.10 * (1.0 - risk)
        + stage_bonus
    )
    return round(max(0.42, min(0.94, raw)), 3)


def _assign_lab_clusters(
    personas: list[dict[str, Any]],
    *,
    cluster_size: int = 6,
    rng: random.Random | None = None,
) -> tuple[dict[str, str | None], dict[str, list[str]], int]:
    """Deterministically assign some personas to lab/team clusters and leave independent adopters solo."""
    solo_prob_by_stage = {
        "undergrad": 0.55,
        "phd_student": 0.45,
        "postdoc": 0.35,
        "statistician_data_analyst": 0.50,
        "lab_tech_manager": 0.15,
        "staff_scientist": 0.20,
        "pi_faculty": 0.10,
        "core_facility_lead": 0.08,
        "industry_biotech_researcher": 0.10,
    }
    local_rng = rng if rng is not None else random.Random(0)
    buckets: dict[tuple[str, str, str], list[str]] = defaultdict(list)
    persona_to_cluster: dict[str, str | None] = {}
    independent_count = 0

    for p in personas:
        base_solo = solo_prob_by_stage.get(p["career_stage"], 0.20)
        if p["institution_type"] == "community_biolab_incubator":
            base_solo = max(base_solo, 0.75)
        elif p.get("sector") == "industry" and p["institution_type"] in ("pharma_cro", "diagnostics_clinical_lab"):
            base_solo = min(base_solo, 0.08)

        if local_rng.random() < base_solo:
            persona_to_cluster[p["id"]] = None
            independent_count += 1
        else:
            buckets[(p["institution_type"], p["discipline"], p["region_access_status"])].append(p["id"])

    cluster_members: dict[str, list[str]] = {}
    c_idx = 0
    for _, pids in sorted(buckets.items()):
        for i in range(0, len(pids), cluster_size):
            chunk = pids[i : i + cluster_size]
            if len(chunk) == 1:
                persona_to_cluster[chunk[0]] = None
                independent_count += 1
                continue
            cid = f"lab-{c_idx:04d}"
            cluster_members[cid] = chunk
            for pid in chunk:
                persona_to_cluster[pid] = cid
            c_idx += 1
    return persona_to_cluster, cluster_members, independent_count


def _select_anchor_ids(personas: list[dict[str, Any]], anchor_count: int) -> list[str]:
    """Deterministically pick diverse persistent anchor agents across stances & stages."""
    if anchor_count <= 0:
        return []
    by_bucket: dict[tuple[str, str], list[str]] = defaultdict(list)
    for p in personas:
        bucket = (
            p["standard_setting_posture"]["baseline_adoption_stance"],
            p["career_stage"],
        )
        by_bucket[bucket].append(p["id"])

    anchors: list[str] = []
    buckets = sorted(by_bucket.keys())
    idx = 0
    while len(anchors) < min(anchor_count, len(personas)):
        added_any = False
        for b in buckets:
            if idx < len(by_bucket[b]):
                anchors.append(by_bucket[b][idx])
                added_any = True
                if len(anchors) >= anchor_count:
                    break
        if not added_any:
            break
        idx += 1
    return anchors


def _stratified_sample_ids(
    personas: list[dict[str, Any]],
    *,
    sample_size: int,
    exclude_ids: set[str],
    rng: random.Random,
) -> list[str]:
    """Sample active agents stratified by career_stage x region_access_status."""
    eligible = [p for p in personas if p["id"] not in exclude_ids]
    if sample_size <= 0 or not eligible:
        return []
    if sample_size >= len(eligible):
        return [p["id"] for p in eligible]

    strata: dict[tuple[str, str], list[str]] = defaultdict(list)
    for p in eligible:
        strata[(p["career_stage"], p["region_access_status"])].append(p["id"])

    selected: list[str] = []
    total_eligible = len(eligible)
    for _, ids in sorted(strata.items()):
        exact = sample_size * (len(ids) / total_eligible)
        take = min(len(ids), int(exact))
        if take > 0:
            selected.extend(rng.sample(ids, take))

    remaining_needed = sample_size - len(selected)
    if remaining_needed > 0:
        selected_set = set(selected)
        leftover = [p["id"] for p in eligible if p["id"] not in selected_set]
        selected.extend(rng.sample(leftover, min(remaining_needed, len(leftover))))
    return selected


def _classify_constraints(
    persona: dict[str, Any],
    state: dict[str, Any],
    *,
    memory: AgentMemory | None = None,
) -> tuple[dict[str, float], dict[str, float]]:
    """Separate hard blockers (non-negotiable gates) from tolerable workflow/pricing friction."""
    pol = persona["policy_sensitivities"]
    pricing = persona["pricing_sensitivity"]

    eff_geo = pol["geo_block_impact"] * state["geo_block_multiplier"]
    eff_hipaa = pol["hipaa_phi_blocker"] * state["hipaa_multiplier"]
    eff_soc2 = pol["soc2_part11_gxp_blocker"] * state["soc2_part11_multiplier"]
    eff_mobile = pol["desktop_no_mobile_offline_friction"] * state["mobile_offline_multiplier"]
    eff_docx = pol["docx_export_gap_friction"] * state["docx_multiplier"]
    eff_quantify = pol["quantify_bundle_limit_friction"] * state["quantify_multiplier"]
    eff_justin = pol["justin_sensitive_trigger_friction"] * state["justin_multiplier"]

    hard_blockers: dict[str, float] = {}
    if eff_geo >= 0.75:
        hard_blockers["us_only_geo_block"] = round(eff_geo, 3)
    if eff_hipaa >= 0.75:
        hard_blockers["no_hipaa_phi_baa"] = round(eff_hipaa, 3)
    if eff_soc2 >= 0.78:
        hard_blockers["no_soc2_part11_gxp"] = round(eff_soc2, 3)
    if (
        persona.get("sector") == "industry"
        and pricing.get("blocked_by_coming_soon_tiers")
        and not state["coming_soon_launched"]
        and eff_soc2 >= 0.68
    ):
        hard_blockers["coming_soon_team_tiers_required"] = round(max(0.72, eff_soc2), 3)

    tolerable_frictions: dict[str, float] = {}
    if eff_mobile >= 0.50:
        tolerable_frictions["desktop_only_no_offline"] = round(eff_mobile, 3)
    if eff_docx >= 0.50:
        tolerable_frictions["no_docx_run_export"] = round(eff_docx, 3)
    if eff_quantify >= 0.50:
        tolerable_frictions["quantify_bundle_limits"] = round(eff_quantify, 3)
    if eff_justin >= 0.52 or (memory is not None and memory.justin_false_positive_events > 0 and state["justin_multiplier"] > 0.5):
        tolerable_frictions["justin_sensitive_data_triggers"] = round(max(0.55, eff_justin), 3)
    if persona["competitor_switching_friction"] >= 0.55:
        tolerable_frictions["switching_inertia"] = round(float(persona["competitor_switching_friction"]), 3)
    if (memory is not None and memory.hit_credit_wall and not memory.credit_wall_upgraded) or (
        pricing["willingness_to_pay_usd_mo"] < state["pro_price_monthly_usd"]
        and pricing["credit_cap_concern"] in ("medium", "high")
    ):
        tolerable_frictions["community_100_credit_2gb_cap"] = 0.58 if (memory and memory.hit_credit_wall) else 0.52
    if pricing["willingness_to_pay_usd_mo"] < state["pro_price_monthly_usd"]:
        tolerable_frictions["pro_18_mo_price_threshold"] = round(
            min(0.85, (state["pro_price_monthly_usd"] - pricing["willingness_to_pay_usd_mo"]) / max(state["pro_price_monthly_usd"], 1)),
            3,
        )
    if pricing.get("blocked_by_coming_soon_tiers") and not state["coming_soon_launched"] and "coming_soon_team_tiers_required" not in hard_blockers:
        tolerable_frictions["coming_soon_team_tiers_preferred"] = 0.54

    return hard_blockers, tolerable_frictions


def _select_participation_action(
    persona: dict[str, Any],
    *,
    opinion: float,
    inertia: float,
    hard_blockers: dict[str, float],
    active_objections: list[str],
    mem: AgentMemory | None,
    rng: random.Random,
) -> str:
    """Choose realistic social participation mode: `exit`, `post`, `read`, or `lurk`."""
    if hard_blockers:
        return "exit"
    if mem is not None and mem.exposures >= 2 and opinion < 0.34 and len(active_objections) >= 2:
        return "exit"

    extraversion = float(persona["personality_ocean"]["extraversion"])
    extremity = abs(opinion - 0.50)

    post_prob = max(0.08, min(0.68, 0.14 + 0.30 * extraversion + 0.45 * extremity - 0.18 * inertia))
    read_prob = max(0.18, min(0.55, 0.34 + 0.16 * persona["personality_ocean"]["openness"]))
    roll = rng.random()
    if roll < post_prob:
        return "post"
    if roll < post_prob + read_prob:
        return "read"
    return "lurk"


def _scale_1_10(raw_0_1: float) -> float:
    return round(max(1.0, min(10.0, 1.0 + 9.0 * raw_0_1)), 2)


def _compute_1_to_10_scorecard(
    persona: dict[str, Any],
    state: dict[str, Any],
    *,
    opinion: float,
    workflow_fit: float,
    feature_appeal: float,
    open_std_appeal: float,
    comp_label: str,
    hard_blockers: dict[str, float],
    tolerable_frictions: dict[str, float],
) -> dict[str, Any]:
    """Compute interpretable 1-10 ratings for Runline features, value, and incumbent comparison."""
    pol = persona["policy_sensitivities"]
    pricing = persona["pricing_sensitivity"]
    gripes = set(persona["behavioral_gripes"])
    f_scores = persona.get("runline_feature_interests", {}).get("feature_interest_scores", {})

    eff_geo = pol["geo_block_impact"] * state["geo_block_multiplier"]
    eff_hipaa = pol["hipaa_phi_blocker"] * state["hipaa_multiplier"]
    eff_soc2 = pol["soc2_part11_gxp_blocker"] * state["soc2_part11_multiplier"]
    eff_mobile = pol["desktop_no_mobile_offline_friction"] * state["mobile_offline_multiplier"]
    eff_docx = pol["docx_export_gap_friction"] * state["docx_multiplier"]
    eff_quantify = pol["quantify_bundle_limit_friction"] * state["quantify_multiplier"]
    eff_justin = pol["justin_sensitive_trigger_friction"] * state["justin_multiplier"]

    workflow_suite_1_10 = _scale_1_10(
        0.55 * workflow_fit
        + 0.45 * feature_appeal
        - 0.16 * eff_mobile
        - 0.14 * eff_docx
        - 0.12 * eff_quantify
    )

    affordability_01 = min(1.0, pricing["willingness_to_pay_usd_mo"] / max(state["pro_price_monthly_usd"], 1))
    tier_penalty = 0.25 if "coming_soon_team_tiers_required" in hard_blockers else (
        0.10 if "coming_soon_team_tiers_preferred" in tolerable_frictions else 0.0
    )
    spend_bonus = 0.18 if pricing.get("current_estimated_tool_spend_usd_mo", 0) >= 15 else 0.0
    pricing_value_1_10 = _scale_1_10(
        0.42 * affordability_01
        + 0.35 * pricing["trial_7d_no_card_appeal"]
        + spend_bonus
        - tier_penalty
        - (0.12 if "community_100_credit_2gb_cap" in tolerable_frictions else 0.0)
    )

    open_standards_1_10 = _scale_1_10(
        open_std_appeal - (0.12 if "no_soc2_part11_gxp" in hard_blockers else 0.0)
    )

    raw_compliance = 1.0 - max(eff_geo, eff_hipaa, eff_soc2)
    compliance_readiness_1_10 = _scale_1_10(raw_compliance)
    if hard_blockers:
        compliance_readiness_1_10 = min(compliance_readiness_1_10, 2.5)

    ai_ux_1_10 = _scale_1_10(
        0.88 - (0.30 * eff_mobile + 0.28 * eff_docx + 0.30 * eff_justin)
    )

    incumbent_base = {
        "Benchling": 6.9,
        "Revvity Signals Notebook": 7.1,
        "SciNote": 6.6,
        "RSpace": 6.5,
        "LabArchives": 6.3,
        "eLabFTW (self-hosted)": 6.5,
        "protocols.io + GraphPad Prism": 6.9,
        "Elicit / SciSpace / Consensus + Zotero": 6.7,
        "Paper/Word + GraphPad Prism": 7.2,
        "RStudio / SAS / Quarto Workbench": 7.5,
        "Custom LIMS + JMP/OriginPro/SPSS": 6.4,
        "OneNote/Notion + Python/R": 6.7,
        "Excel/Folders + R/EndNote": 5.8,
        "Paper + Excel/Word/Google (No Lab Software)": 5.3,
    }.get(comp_label, 6.0)
    if comp_label in ("Benchling", "Revvity Signals Notebook") and "benchling_seat_creep_and_lock_in" in gripes:
        incumbent_base -= 0.7
    if "Prism" in comp_label and "graphpad_prism_license_cost" in gripes:
        incumbent_base -= 0.6
    if comp_label == "eLabFTW (self-hosted)" and "tool_fatigue_another_subscription" in gripes:
        incumbent_base += 0.3
    if "Paper + Excel/Word/Google" in comp_label and (
        "scattered_excel_and_usb_data" in gripes or "reproducibility_and_audit_trail_gaps" in gripes
    ):
        incumbent_base -= 0.5
    incumbent_rating_1_10 = round(max(1.0, min(10.0, incumbent_base)), 2)

    hard_pen = max(hard_blockers.values()) if hard_blockers else 0.0
    comp_vs_raw = (
        0.52 * opinion
        + 0.25 * workflow_fit
        + 0.23 * open_std_appeal
        - 0.18 * float(persona["competitor_switching_friction"])
        - 0.35 * hard_pen
    )
    competitor_comparison_1_10 = _scale_1_10(comp_vs_raw)
    net_switch_advantage = round(competitor_comparison_1_10 - incumbent_rating_1_10, 2)

    feature_ratings = {
        "protocols": _scale_1_10(float(f_scores.get("protocols_library_and_versioning", 0.55)) - 0.16 * eff_mobile),
        "bench_timers_execution": _scale_1_10(float(f_scores.get("bench_timers_and_live_execution", 0.45)) - 0.40 * eff_mobile),
        "notebook_run_capture": _scale_1_10(float(f_scores.get("notebook_run_capture", 0.65)) - 0.24 * eff_docx - 0.14 * eff_mobile),
        "sign_and_lock_certificates": _scale_1_10(float(f_scores.get("sign_and_lock_run_certificates", 0.58)) - 0.36 * eff_soc2),
        "analyzer_literature": _scale_1_10(float(f_scores.get("analyzer_literature_synthesis", 0.55)) - (0.12 if "community_100_credit_2gb_cap" in tolerable_frictions else 0.0)),
        "quantify_stats_plotting": _scale_1_10(float(f_scores.get("quantify_stats_and_plotting", 0.62)) - 0.26 * eff_quantify - 0.12 * eff_docx),
        "diagnostics_troubleshooting": _scale_1_10(float(f_scores.get("diagnostics_assay_troubleshooting", 0.50)) - 0.10 * eff_mobile),
        "justin_ai": _scale_1_10(float(f_scores.get("justin_ai_assistant", 0.48)) - 0.42 * eff_justin - (0.10 if "community_100_credit_2gb_cap" in tolerable_frictions else 0.0)),
        "open_verifiable_exports": _scale_1_10(float(f_scores.get("open_verifiable_exports", 0.72))),
    }

    overall_1_10 = round(
        0.24 * workflow_suite_1_10
        + 0.18 * pricing_value_1_10
        + 0.16 * open_standards_1_10
        + 0.18 * compliance_readiness_1_10
        + 0.12 * ai_ux_1_10
        + 0.12 * competitor_comparison_1_10,
        2,
    )
    if hard_blockers:
        overall_1_10 = round(min(overall_1_10, 3.8), 2)

    return {
        "overall_rating_1_10": max(1.0, min(10.0, overall_1_10)),
        "dimension_ratings_1_10": {
            "workflow_and_feature_suite": workflow_suite_1_10,
            "pricing_and_tier_value": pricing_value_1_10,
            "open_standards_and_provenance": open_standards_1_10,
            "compliance_and_access_readiness": compliance_readiness_1_10,
            "ai_and_ux_ergonomics": ai_ux_1_10,
            "competitor_comparison_rating": competitor_comparison_1_10,
        },
        "incumbent_baseline_rating_1_10": incumbent_rating_1_10,
        "net_switch_advantage_1_10": net_switch_advantage,
        "feature_ratings_1_10": feature_ratings,
    }


def evaluate_persona_against_state(
    persona: dict[str, Any],
    state: dict[str, Any],
    *,
    peer_sentiment: float,
    cluster_sentiment: float | None = None,
    cluster_veto_delta: float = 0.0,
    rng: random.Random,
    memory: AgentMemory | None = None,
    apply_inertia: bool = True,
) -> dict[str, Any]:
    """Evaluate Runline under current state, lab-cluster context, credit burn, inertia & action."""
    pol = persona["policy_sensitivities"]
    pricing = persona["pricing_sensitivity"]
    std = persona["standard_setting_posture"]
    ocean = persona["personality_ocean"]

    inertia = memory.belief_inertia if memory is not None else compute_belief_inertia(persona)
    hard_blockers, tolerable_frictions = _classify_constraints(persona, state, memory=memory)

    eff_mobile = pol["desktop_no_mobile_offline_friction"] * state["mobile_offline_multiplier"]
    eff_docx = pol["docx_export_gap_friction"] * state["docx_multiplier"]
    eff_quantify = pol["quantify_bundle_limit_friction"] * state["quantify_multiplier"]
    eff_justin = pol["justin_sensitive_trigger_friction"] * state["justin_multiplier"]

    workflow_fit = min(1.0, 0.40 + 0.08 * len(persona["primary_workflows"]))
    feature_appeal = float(persona.get("runline_feature_interests", {}).get("feature_driven_appeal", 0.5))
    open_std_appeal = 0.5 * std["open_format_priority"] + 0.5 * std["reproducibility_weight"]
    gripe_relief = min(1.0, 0.25 * len(persona["behavioral_gripes"]))
    friction_penalty = (
        0.24 * eff_mobile
        + 0.20 * eff_docx
        + 0.14 * eff_quantify
        + 0.16 * eff_justin
        + 0.22 * persona["competitor_switching_friction"]
    ) / 0.96

    # Usage-based penalties from credit wall or Justin trigger hits
    usage_penalty = 0.0
    if memory is not None:
        if memory.hit_credit_wall and not memory.credit_wall_upgraded:
            usage_penalty += 0.06
        if memory.justin_false_positive_events > 0 and state["justin_multiplier"] > 0.5:
            usage_penalty += min(0.08, 0.03 * memory.justin_false_positive_events)

    local_sentiment = cluster_sentiment if cluster_sentiment is not None else peer_sentiment
    blended_peer = 0.65 * local_sentiment + 0.35 * peer_sentiment
    susceptibility = max(0.03, (1.0 - inertia) * (0.35 + 0.65 * ocean["agreeableness"]))
    social_shift = (blended_peer - 0.50) * susceptibility * 0.45
    hard_penalty = max(hard_blockers.values()) if hard_blockers else 0.0

    raw_target = (
        0.28 * workflow_fit
        + 0.14 * feature_appeal
        + 0.24 * open_std_appeal
        + 0.12 * gripe_relief
        + 0.10 * persona["risk_tolerance"]
        + 0.08 * pricing["trial_7d_no_card_appeal"]
        + state["competitor_price_pressure_bonus"]
        + state["price_appeal_bonus"]
        + social_shift
        + cluster_veto_delta
        - 0.30 * friction_penalty
        - 0.32 * hard_penalty
        - usage_penalty
        + rng.uniform(-0.03, 0.03)
    )
    target_opinion = round(max(0.02, min(0.98, raw_target)), 3)

    if apply_inertia and memory is not None:
        opinion = round(
            max(0.02, min(0.98, inertia * memory.opinion_score + (1.0 - inertia) * target_opinion)),
            3,
        )
    else:
        opinion = target_opinion

    target_std_belief = max(
        0.05,
        min(
            0.98,
            0.50 * std["open_format_priority"]
            + 0.28 * std["reproducibility_weight"]
            + 0.22 * opinion
            - (0.14 if "no_soc2_part11_gxp" in hard_blockers else 0.0),
        ),
    )
    if apply_inertia and memory is not None:
        standard_belief = round(
            inertia * memory.standard_belief + (1.0 - inertia) * target_std_belief,
            3,
        )
    else:
        standard_belief = round(target_std_belief, 3)

    hysteresis_margin = 0.04 * inertia if memory is not None else 0.0
    if hard_blockers:
        signup_intent = "blocked_bounce"
    elif memory is not None and memory.signup_intent == "wait_and_see":
        if opinion >= 0.58 + hysteresis_margin and memory.consecutive_positive_exposures >= 1:
            signup_intent = "trial_or_pro_intent"
        elif opinion >= 0.46 + hysteresis_margin:
            signup_intent = "community_free_signup"
        else:
            signup_intent = "wait_and_see"
    elif memory is not None and memory.signup_intent == "community_free_signup":
        if opinion >= 0.58 + hysteresis_margin:
            signup_intent = "trial_or_pro_intent"
        elif opinion < 0.43 - hysteresis_margin:
            signup_intent = "wait_and_see"
        else:
            signup_intent = "community_free_signup"
    else:
        if opinion >= 0.58:
            signup_intent = "trial_or_pro_intent"
        elif opinion >= 0.46:
            signup_intent = "community_free_signup"
        else:
            signup_intent = "wait_and_see"

    can_afford_pro = pricing["willingness_to_pay_usd_mo"] >= state["pro_price_monthly_usd"] * 0.85
    pro_conversion = (
        not hard_blockers
        and signup_intent in ("trial_or_pro_intent", "community_free_signup")
        and can_afford_pro
        and (opinion >= 0.53 or (memory is not None and memory.credit_wall_upgraded))
    )

    if "us_only_geo_block" in hard_blockers or "no_hipaa_phi_baa" in hard_blockers or "no_soc2_part11_gxp" in hard_blockers:
        evaluated_tier = "blocked_ineligible"
    elif "coming_soon_team_tiers_required" in hard_blockers:
        evaluated_tier = "waiting_for_coming_soon_tier"
    elif pro_conversion:
        evaluated_tier = "individual_pro_18_mo_or_180_yr" if state["pro_price_monthly_usd"] >= 18 else "individual_pro_discounted"
    elif signup_intent == "trial_or_pro_intent":
        evaluated_tier = "pro_7d_no_card_trial"
    elif signup_intent == "community_free_signup":
        evaluated_tier = "community_0_mo"
    else:
        evaluated_tier = "status_quo_no_signup"

    comp_name = persona["current_tools"]["eln"]
    comp_seg = persona["current_tools"].get("competitor_segment", "")
    if comp_seg == "statistical_workbench":
        comp_label = "RStudio / SAS / Quarto Workbench"
    elif comp_seg in ("no_specialized_software", "office_suite_only", "google_workspace_only") or comp_name.startswith("None ("):
        comp_label = "Paper + Excel/Word/Google (No Lab Software)"
    elif "Signals" in comp_name:
        comp_label = "Revvity Signals Notebook"
    elif "SciNote" in comp_name:
        comp_label = "SciNote"
    elif "RSpace" in comp_name:
        comp_label = "RSpace"
    elif "eLabFTW" in comp_name:
        comp_label = "eLabFTW (self-hosted)"
    elif "LabArchives" in comp_name:
        comp_label = "LabArchives"
    elif "protocols.io" in comp_name:
        comp_label = "protocols.io + GraphPad Prism"
    elif comp_seg == "ai_literature_stack":
        comp_label = "Elicit / SciSpace / Consensus + Zotero"
    elif "Prism" in persona["current_tools"]["stats"] and "Paper" in comp_name:
        comp_label = "Paper/Word + GraphPad Prism"
    elif "Benchling" in comp_name:
        comp_label = "Benchling"
    elif "OneNote" in comp_name or "Notion" in comp_name:
        comp_label = "OneNote/Notion + Python/R"
    elif "LIMS" in comp_name:
        comp_label = "Custom LIMS + JMP/OriginPro/SPSS"
    else:
        comp_label = "Excel/Folders + R/EndNote"

    if signup_intent == "blocked_bounce" or opinion < 0.45:
        comp_outcome = "lose_to_incumbent"
    elif opinion >= 0.58 and not hard_blockers:
        comp_outcome = "win_over_incumbent"
    else:
        comp_outcome = "hybrid_coexist"

    ranked_hard = [k for k, _ in sorted(hard_blockers.items(), key=lambda kv: -kv[1])]
    ranked_tol = [k for k, _ in sorted(tolerable_frictions.items(), key=lambda kv: -kv[1])]
    active_objections = (ranked_hard + ranked_tol)[:3]
    top_objection = active_objections[0] if active_objections else "none"

    action = _select_participation_action(
        persona,
        opinion=opinion,
        inertia=inertia,
        hard_blockers=hard_blockers,
        active_objections=active_objections,
        mem=memory,
        rng=rng,
    )
    scorecard = _compute_1_to_10_scorecard(
        persona,
        state,
        opinion=opinion,
        workflow_fit=workflow_fit,
        feature_appeal=feature_appeal,
        open_std_appeal=open_std_appeal,
        comp_label=comp_label,
        hard_blockers=hard_blockers,
        tolerable_frictions=tolerable_frictions,
    )

    return {
        "persona_id": persona["id"],
        "sector": persona.get("sector", "academic"),
        "career_stage": persona["career_stage"],
        "discipline": persona["discipline"],
        "institution_type": persona["institution_type"],
        "competitor_segment": comp_seg,
        "adoption_topology": "independent_solo" if (memory is None or memory.cluster_id is None) else "lab_or_team_cluster",
        "opinion_score": opinion,
        "target_opinion": target_opinion,
        "belief_inertia": inertia,
        "standard_belief": standard_belief,
        "signup_intent": signup_intent,
        "pro_conversion_intent": pro_conversion,
        "evaluated_tier": evaluated_tier,
        "hard_blockers": ranked_hard,
        "tolerable_frictions": ranked_tol,
        "top_objection": top_objection,
        "active_objections": active_objections,
        "competitor_label": comp_label,
        "competitor_outcome": comp_outcome,
        "action": action,
        "scorecard_1_10": scorecard,
        "hit_credit_wall": bool(memory.hit_credit_wall) if memory is not None else False,
        "credit_wall_upgraded": bool(memory.credit_wall_upgraded) if memory is not None else False,
        "justin_trigger_hits": int(memory.justin_false_positive_events) if memory is not None else 0,
        "status_quo_retained": bool(memory is not None and signup_intent == memory.signup_intent),
    }


def _select_eval_pool(
    personas: list[dict[str, Any]],
    *,
    eval_pool_size: int | None,
    rng: random.Random,
) -> list[dict[str, Any]]:
    if eval_pool_size is None or len(personas) <= eval_pool_size:
        return personas
    sampled_ids = set(_stratified_sample_ids(personas, sample_size=eval_pool_size, exclude_ids=set(), rng=rng))
    return [p for p in personas if p["id"] in sampled_ids]


def _simulate_usage_and_triggers(
    persona: dict[str, Any],
    mem: AgentMemory,
    state: dict[str, Any],
    rng: random.Random,
) -> None:
    """Simulate AI credit burn toward Community 100-credit cap and Justin trigger hits."""
    if mem.signup_intent == "blocked_bounce" or mem.exited:
        return

    wf = set(persona["primary_workflows"])
    round_burn = 14
    if "justin_ai" in wf:
        round_burn += 26
    if "analyzer_literature" in wf:
        round_burn += 20
    if "quantify_stats_plotting" in wf:
        round_burn += 15
    if "diagnostics_troubleshooting" in wf:
        round_burn += 12

    mem.cumulative_ai_credits_used += round_burn
    if mem.evaluated_tier == "community_0_mo" and mem.cumulative_ai_credits_used >= 100 and not mem.hit_credit_wall:
        mem.hit_credit_wall = True
        wtp = float(persona["pricing_sensitivity"]["willingness_to_pay_usd_mo"])
        if wtp >= state["pro_price_monthly_usd"] * 0.85 and mem.opinion_score >= 0.48:
            mem.credit_wall_upgraded = True

    justin_sens = float(persona["policy_sensitivities"]["justin_sensitive_trigger_friction"]) * state["justin_multiplier"]
    if "justin_ai" in wf and justin_sens >= 0.45 and rng.random() < (justin_sens * 0.55):
        mem.justin_false_positive_events += 1


def _compute_cluster_signals(
    cluster_members: dict[str, list[str]],
    persona_by_id: dict[str, dict[str, Any]],
    memories: dict[str, AgentMemory],
    state: dict[str, Any],
) -> tuple[dict[str, float], dict[str, float]]:
    """Compute per-lab cluster mean opinion and PI/IT veto or champion lift."""
    cluster_sentiment: dict[str, float] = {}
    cluster_veto_delta: dict[str, float] = {}

    for cid, pids in cluster_members.items():
        if not pids:
            continue
        cluster_sentiment[cid] = round(
            sum(memories[pid].opinion_score for pid in pids) / len(pids),
            3,
        )
        lead_opinions = []
        pi_docx_veto = False
        industry_gate_veto = False

        for pid in pids:
            p = persona_by_id[pid]
            mem = memories[pid]
            if p["career_stage"] in ("pi_faculty", "core_facility_lead", "lab_tech_manager"):
                lead_opinions.append(mem.opinion_score)
                if p.get("sector") == "academic" and not state["docx_run_export"] and p["policy_sensitivities"]["docx_export_gap_friction"] >= 0.72:
                    pi_docx_veto = True
            if p.get("sector") == "industry" and not state["coming_soon_launched"] and p["policy_sensitivities"]["soc2_part11_gxp_blocker"] >= 0.78:
                industry_gate_veto = True

        delta = 0.0
        if industry_gate_veto:
            delta -= 0.07
        elif pi_docx_veto:
            delta -= 0.05
        elif lead_opinions and (sum(lead_opinions) / len(lead_opinions)) >= 0.60:
            delta += 0.06
        cluster_veto_delta[cid] = round(delta, 3)

    return cluster_sentiment, cluster_veto_delta


def _normalize_shock_schedule(
    shocks: list[str] | None,
    shock_round: int,
    shock_schedule: dict[int, list[str]] | None,
) -> dict[int, list[str]]:
    merged: dict[int, list[str]] = defaultdict(list)
    if shocks:
        merged[shock_round].extend(shocks)
    if shock_schedule:
        for r_idx, names in shock_schedule.items():
            merged[int(r_idx)].extend(names)
    return {k: list(dict.fromkeys(v)) for k, v in sorted(merged.items()) if v}


def run_simulation(
    personas: list[dict[str, Any]],
    *,
    rounds: int = 4,
    sample_size: int = 80,
    anchor_count: int = 12,
    seed: int = DEFAULT_SEED,
    shocks: list[str] | None = None,
    shock_round: int = 2,
    shock_schedule: dict[int, list[str]] | None = None,
    eval_pool_size: int | None = 15000,
    market_profile: str = DEFAULT_MARKET_PROFILE,
    season: str = DEFAULT_SEASON,
    enable_llm_dialogue: bool = False,
    max_llm_turns_per_round: int = 8,
    seed_report: str | None = None,
) -> dict[str, Any]:
    """Run a multi-round stratified OASIS-style simulation with threads, lab clusters & shocks."""
    if rounds < 1:
        raise ValueError("rounds must be >= 1")
    if not personas:
        raise ValueError("personas list cannot be empty")

    rng = random.Random(seed)
    pool = _select_eval_pool(personas, eval_pool_size=eval_pool_size, rng=rng)
    brief = parse_seed_brief(seed_report)
    state = resolve_product_state()
    if brief["inferred_shocks"]:
        state = apply_shocks(state, brief["inferred_shocks"])
    persona_by_id = {p["id"]: p for p in pool}
    anchor_ids = _select_anchor_ids(pool, anchor_count)
    anchor_set = set(anchor_ids)
    persona_to_cluster, cluster_members, independent_count = _assign_lab_clusters(
        pool, cluster_size=6, rng=rng
    )
    schedule_map = _normalize_shock_schedule(shocks, shock_round, shock_schedule)

    memories: dict[str, AgentMemory] = {}
    for p in pool:
        init_eval = evaluate_persona_against_state(p, state, peer_sentiment=0.5, rng=rng, apply_inertia=False)
        memories[p["id"]] = AgentMemory(
            persona_id=p["id"],
            opinion_score=init_eval["opinion_score"],
            standard_belief=init_eval["standard_belief"],
            belief_inertia=init_eval["belief_inertia"],
            signup_intent=init_eval["signup_intent"],
            pro_conversion_intent=init_eval["pro_conversion_intent"],
            evaluated_tier=init_eval["evaluated_tier"],
            cluster_id=persona_to_cluster[p["id"]],
            exited=False,
        )

    round_logs: list[dict[str, Any]] = []
    peer_sentiment = 0.50
    recent_feed_summary = "baseline"
    social = SocialNetwork(pool, rng=rng, brief_context=brief)

    for round_idx in range(1, rounds + 1):
        shocks_applied_this_round: list[str] = []
        if round_idx in schedule_map:
            shocks_applied_this_round = schedule_map[round_idx]
            state = apply_shocks(state, shocks_applied_this_round)
            for mem in memories.values():
                if mem.exited:
                    mem.exited = False

        cluster_sentiment, cluster_veto_delta = _compute_cluster_signals(
            cluster_members, persona_by_id, memories, state
        )

        non_exited_pool = [p for p in pool if not memories[p["id"]].exited]
        active_anchors = [aid for aid in anchor_ids if not memories[aid].exited]
        sampled_ids = _stratified_sample_ids(
            non_exited_pool,
            sample_size=sample_size,
            exclude_ids=anchor_set,
            rng=rng,
        )
        active_ids = active_anchors + sampled_ids

        evals: list[dict[str, Any]] = []
        posted_evals: list[dict[str, Any]] = []
        action_counts: Counter[str] = Counter()
        objection_counts: Counter[str] = Counter()
        flips_this_round = 0
        retained_this_round = 0
        llm_budget = max_llm_turns_per_round if enable_llm_dialogue else 0

        for pid in active_ids:
            mem = memories[pid]
            p = persona_by_id[pid]
            prev_intent = mem.signup_intent
            _simulate_usage_and_triggers(p, mem, state, rng)

            ranked_posts = social.rank_feed_for_agent(p, current_round=round_idx, top_k=4)
            # Personalized feed sentiment from ranked posts this agent actually saw
            personalized_feed = peer_sentiment
            if ranked_posts:
                w_sum = sum(
                    post.sentiment * (1.0 + min(1.5, 0.2 * max(0, post.upvotes)))
                    for post in ranked_posts
                )
                w_tot = sum(1.0 + min(1.5, 0.2 * max(0, post.upvotes)) for post in ranked_posts)
                personalized_feed = round(w_sum / max(w_tot, 1e-6), 3)

            cid = mem.cluster_id
            ev = evaluate_persona_against_state(
                p,
                state,
                peer_sentiment=personalized_feed,
                cluster_sentiment=cluster_sentiment.get(cid, peer_sentiment) if cid else None,
                cluster_veto_delta=cluster_veto_delta.get(cid, 0.0) if cid else 0.0,
                rng=rng,
                memory=mem,
                apply_inertia=True,
            )
            evals.append(ev)
            action_counts[ev["action"]] += 1

            # Social interactions: read/upvote/downvote/reply/follow, and publish new posts
            if ev["action"] in ("read", "post"):
                _, llm_used_reply = social.interact_with_feed(
                    p,
                    ev,
                    ranked_posts,
                    round_idx=round_idx,
                    rng=rng,
                    allow_reply=(ev["action"] in ("read", "post")),
                    enable_llm_dialogue=enable_llm_dialogue,
                    llm_budget_remaining=llm_budget,
                )
                llm_budget = max(0, llm_budget - llm_used_reply)

            if ev["action"] == "post":
                posted_evals.append(ev)
                _, llm_used_post = social.publish_post(
                    p,
                    ev,
                    round_idx=round_idx,
                    enable_llm_dialogue=enable_llm_dialogue,
                    llm_budget_remaining=llm_budget,
                )
                llm_budget = max(0, llm_budget - llm_used_post)

            for obj in ev["active_objections"]:
                objection_counts[obj] += 1

            if ev["signup_intent"] != prev_intent:
                mem.stance_flips += 1
                flips_this_round += 1
            else:
                retained_this_round += 1

            if ev["opinion_score"] >= 0.54 and not ev["hard_blockers"]:
                mem.consecutive_positive_exposures += 1
            else:
                mem.consecutive_positive_exposures = 0

            mem.opinion_score = ev["opinion_score"]
            mem.standard_belief = ev["standard_belief"]
            mem.signup_intent = ev["signup_intent"]
            mem.pro_conversion_intent = ev["pro_conversion_intent"]
            mem.evaluated_tier = ev["evaluated_tier"]
            mem.exposures += 1
            if ev["action"] == "exit":
                mem.exited = True
            mem.push_reaction(f"R{round_idx}:{ev['action']}({ev['top_objection']})")
            if ev["action"] in ("read", "post"):
                mem.push_feed_note(f"R{round_idx}:{recent_feed_summary}")

        if shocks_applied_this_round:
            active_set = set(active_ids)
            for pid, p in persona_by_id.items():
                if pid not in active_set:
                    mem = memories[pid]
                    cid = mem.cluster_id
                    ev_bg = evaluate_persona_against_state(
                        p,
                        state,
                        peer_sentiment=peer_sentiment,
                        cluster_sentiment=cluster_sentiment.get(cid, peer_sentiment) if cid else None,
                        cluster_veto_delta=cluster_veto_delta.get(cid, 0.0) if cid else 0.0,
                        rng=rng,
                        memory=mem,
                        apply_inertia=True,
                    )
                    mem.opinion_score = ev_bg["opinion_score"]
                    mem.standard_belief = ev_bg["standard_belief"]
                    mem.signup_intent = ev_bg["signup_intent"]
                    mem.pro_conversion_intent = ev_bg["pro_conversion_intent"]
                    mem.evaluated_tier = ev_bg["evaluated_tier"]
                    mem.exited = ev_bg["action"] == "exit"

        round_mean_opinion = round(
            sum(e["opinion_score"] for e in evals) / max(len(evals), 1),
            3,
        )
        feed_source = posted_evals or [e for e in evals if e["action"] != "exit"] or evals
        peer_sentiment = round(
            sum(e["opinion_score"] for e in feed_source) / max(len(feed_source), 1),
            3,
        )
        top_obj = objection_counts.most_common(1)[0][0] if objection_counts else "none"
        recent_feed_summary = f"sentiment={peer_sentiment},top={top_obj}"

        round_logs.append(
            {
                "round": round_idx,
                "active_agents": len(active_ids),
                "anchor_agents": len(active_anchors),
                "stratified_sample_agents": len(sampled_ids),
                "shocks_applied": shocks_applied_this_round,
                "round_mean_opinion": round_mean_opinion,
                "feed_post_sentiment": peer_sentiment,
                "round_mean_standard_belief": round(
                    sum(e["standard_belief"] for e in evals) / max(len(evals), 1),
                    3,
                ),
                "action_counts": dict(action_counts),
                "stance_flips": flips_this_round,
                "status_quo_retained": retained_this_round,
                "top_round_objections": objection_counts.most_common(5),
                "sample_anchor_highlights": [
                    {
                        "id": ev["persona_id"],
                        "name": persona_by_id[ev["persona_id"]]["name"],
                        "career_stage": persona_by_id[ev["persona_id"]]["career_stage"],
                        "sector": persona_by_id[ev["persona_id"]].get("sector", "academic"),
                        "region": persona_by_id[ev["persona_id"]]["location_region"],
                        "action": ev["action"],
                        "evaluated_tier": ev["evaluated_tier"],
                        "hard_blockers": ev["hard_blockers"],
                        "top_objection": ev["top_objection"],
                        "opinion_score": ev["opinion_score"],
                        "belief_inertia": ev["belief_inertia"],
                        "quote": persona_by_id[ev["persona_id"]]["voice_profile"]["signature_quote"],
                    }
                    for ev in evals[: min(5, len(active_anchors))]
                ],
            }
        )

    final_cluster_sentiment, final_cluster_veto = _compute_cluster_signals(
        cluster_members, persona_by_id, memories, state
    )
    final_evals = [
        evaluate_persona_against_state(
            p,
            state,
            peer_sentiment=peer_sentiment,
            cluster_sentiment=(
                final_cluster_sentiment.get(memories[p["id"]].cluster_id, peer_sentiment)
                if memories[p["id"]].cluster_id
                else None
            ),
            cluster_veto_delta=(
                final_cluster_veto.get(memories[p["id"]].cluster_id, 0.0)
                if memories[p["id"]].cluster_id
                else 0.0
            ),
            rng=rng,
            memory=memories[p["id"]],
            apply_inertia=True,
        )
        for p in pool
    ]

    market_launch_funnel = compute_market_launch_funnel(
        final_evals,
        persona_by_id,
        round_logs,
        state,
        market_profile=market_profile,
        season=season,
    )

    return {
        "config": {
            "source_cohort_size": len(personas),
            "cohort_size": len(pool),
            "lab_clusters": len(cluster_members),
            "independent_agents": independent_count,
            "rounds": rounds,
            "sample_size_per_round": sample_size,
            "anchor_count": len(anchor_ids),
            "seed": seed,
            "shock_schedule": {str(k): v for k, v in schedule_map.items()},
            "final_active_shocks": state["active_shocks"],
            "market_profile": market_profile,
            "season": market_launch_funnel["season"],
            "enable_llm_dialogue": enable_llm_dialogue,
        },
        "seed_brief": brief,
        "round_logs": round_logs,
        "final_cohort_evaluations": final_evals,
        "market_launch_funnel": market_launch_funnel,
        "social_feed_summary": social.summarize(top_n=6),
        "anchor_memories": [
            {
                "persona_id": aid,
                "cluster_id": memories[aid].cluster_id,
                "belief_inertia": memories[aid].belief_inertia,
                "exposures": memories[aid].exposures,
                "stance_flips": memories[aid].stance_flips,
                "exited": memories[aid].exited,
                "cumulative_ai_credits_used": memories[aid].cumulative_ai_credits_used,
                "hit_credit_wall": memories[aid].hit_credit_wall,
                "credit_wall_upgraded": memories[aid].credit_wall_upgraded,
                "justin_false_positive_events": memories[aid].justin_false_positive_events,
                "opinion_score": memories[aid].opinion_score,
                "standard_belief": memories[aid].standard_belief,
                "signup_intent": memories[aid].signup_intent,
                "pro_conversion_intent": memories[aid].pro_conversion_intent,
                "evaluated_tier": memories[aid].evaluated_tier,
                "recent_reactions": memories[aid].recent_reactions,
                "last_seen_feed": memories[aid].last_seen_feed,
            }
            for aid in anchor_ids
        ],
    }


def run_ensemble_simulation(
    personas: list[dict[str, Any]],
    *,
    seeds: list[int],
    rounds: int = 4,
    sample_size: int = 80,
    anchor_count: int = 12,
    shocks: list[str] | None = None,
    shock_round: int = 2,
    shock_schedule: dict[int, list[str]] | None = None,
    eval_pool_size: int | None = 15000,
    market_profile: str = DEFAULT_MARKET_PROFILE,
    season: str = DEFAULT_SEASON,
    enable_llm_dialogue: bool = False,
    max_llm_turns_per_round: int = 8,
    seed_report: str | None = None,
) -> dict[str, Any]:
    """Run multi-seed ensemble simulations to measure cross-seed spread & disagreement."""
    if not seeds:
        raise ValueError("seeds list must not be empty")
    runs: list[dict[str, Any]] = []
    for seed in seeds:
        runs.append(
            run_simulation(
                personas,
                rounds=rounds,
                sample_size=sample_size,
                anchor_count=anchor_count,
                seed=seed,
                shocks=shocks,
                shock_round=shock_round,
                shock_schedule=shock_schedule,
                eval_pool_size=eval_pool_size,
                market_profile=market_profile,
                season=season,
                enable_llm_dialogue=enable_llm_dialogue,
                max_llm_turns_per_round=max_llm_turns_per_round,
                seed_report=seed_report,
            )
        )
    return {
        "ensemble_seeds": list(seeds),
        "run_count": len(runs),
        "runs": runs,
    }
