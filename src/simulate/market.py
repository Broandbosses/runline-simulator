"""Real-world launch traction, seasonality, mid-project lock, D1/D7/D30 retention, and PLG funnel model."""

from __future__ import annotations

from collections import Counter
import json
from pathlib import Path
from typing import Any

from src.config import SEEDS_DIR

DEFAULT_MARKET_PROFILE = "realistic_day1_launch"
DEFAULT_SEASON = "spring_pilot"


def load_market_config(seed_dir: Path = SEEDS_DIR) -> dict[str, Any]:
    path = seed_dir / "market_traction_seed.json"
    with path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def load_market_profiles(seed_dir: Path = SEEDS_DIR) -> dict[str, Any]:
    return load_market_config(seed_dir)["profiles"]


def compute_market_launch_funnel(
    final_evals: list[dict[str, Any]],
    persona_by_id: dict[str, dict[str, Any]],
    round_logs: list[dict[str, Any]],
    state: dict[str, Any],
    *,
    market_profile: str = DEFAULT_MARKET_PROFILE,
    season: str = DEFAULT_SEASON,
    seed_dir: Path = SEEDS_DIR,
) -> dict[str, Any]:
    """Project cold-start awareness, mid-project lock deferral, D1/D7/D30 retention & TAM conversion."""
    raw_cfg = load_market_config(seed_dir)
    profiles = raw_cfg["profiles"]
    seasons = raw_cfg["seasonality_multipliers"]

    if market_profile not in profiles:
        raise ValueError(
            f"Unknown market_profile '{market_profile}'. Available: {', '.join(sorted(profiles))}"
        )
    effective_season = state.get("season_override") or season
    if effective_season not in seasons:
        raise ValueError(
            f"Unknown season '{effective_season}'. Available: {', '.join(sorted(seasons))}"
        )

    cfg = profiles[market_profile]
    season_cfg = seasons[effective_season]
    total = max(len(final_evals), 1)
    rounds = max(len(round_logs), 1)

    unblocked_evals = [e for e in final_evals if not e.get("hard_blockers")]
    signup_intent_evals = [
        e for e in final_evals if e["signup_intent"] in ("trial_or_pro_intent", "community_free_signup")
    ]
    pro_intent_evals = [e for e in final_evals if e["pro_conversion_intent"]]

    latent_signup_share = len(signup_intent_evals) / total
    latent_pro_share = len(pro_intent_evals) / total

    acad_count = sum(1 for p in persona_by_id.values() if p.get("sector") == "academic")
    ind_count = sum(1 for p in persona_by_id.values() if p.get("sector") == "industry")
    acad_frac = acad_count / max(len(persona_by_id), 1)
    ind_frac = ind_count / max(len(persona_by_id), 1)
    ind_k = cfg["industry_k_factor_unblocked"] if state.get("coming_soon_launched") else cfg["industry_k_factor_blocked"]

    mean_feed_sentiment = sum(
        float(r.get("feed_post_sentiment", 0.5)) for r in round_logs
    ) / rounds
    sentiment_wom_mult = max(0.35, min(1.65, 0.5 + (mean_feed_sentiment - 0.45) * 2.2))
    effective_k_factor = round(
        (acad_frac * cfg["academic_k_factor"] + ind_frac * ind_k)
        * sentiment_wom_mult
        * float(season_cfg["lab_switch_mult"]),
        3,
    )

    start_aware_pct = float(cfg["starting_unaided_awareness_pct"])
    organic_reach_pct = start_aware_pct + rounds * float(cfg["wave_reach_gain_pct_per_round"])
    wom_amplified_reach_pct = organic_reach_pct * (1.0 + effective_k_factor)
    cumulative_reach_pct = round(min(35.0, wom_amplified_reach_pct), 3)

    channel_mix = cfg["channel_mix"]
    weighted_intent_quality = sum(
        ch["traffic_share"] * ch["intent_quality"] for ch in channel_mix.values()
    )
    weighted_churn_mult = sum(
        ch["traffic_share"] * ch["churn_mult"] for ch in channel_mix.values()
    )

    # Mid-project switching lock-in ("don't change the engine while flying the plane")
    mid_project_lock_rate = float(season_cfg["mid_project_lock_rate"])
    immediate_switch_ready = 1.0 - mid_project_lock_rate
    sandbox_mult = 1.0 if state.get("no_signup_sandbox_ready") else float(cfg.get("login_wall_penalty", 0.70))

    aware_to_visit = float(cfg["aware_to_visit_rate"])
    raw_visitor_signup = (
        float(cfg["visitor_to_signup_multiplier"])
        * (0.45 + 0.85 * latent_signup_share)
        * weighted_intent_quality
        * sandbox_mult
        * (0.65 + 0.65 * immediate_switch_ready)
    )
    visitor_to_signup_rate = max(0.010, min(0.16, raw_visitor_signup))

    # Shadow bookmarks: intrigued visitors who defer mid-project rather than signing up Day 1
    shadow_bookmark_rate = round(
        max(0.02, min(0.35, latent_signup_share * mid_project_lock_rate * 0.45)),
        4,
    )

    mean_tol_count = sum(len(e.get("tolerable_frictions", [])) for e in (signup_intent_evals or final_evals)) / max(
        len(signup_intent_evals or final_evals), 1
    )
    activation_penalty = min(0.22, 0.045 * mean_tol_count)
    sandbox_bonus = float(state.get("sandbox_activation_bonus", 0.0))
    activation_rate = max(
        0.16,
        min(0.68, float(cfg["base_activation_rate"]) + 0.15 * latent_signup_share + sandbox_bonus - activation_penalty),
    )

    # D1 -> D7 -> D30 productivity retention curve
    retention_scale = max(0.65, min(1.45, 0.72 + 0.75 * activation_rate - 0.03 * mean_tol_count))
    d1_ret = round(min(48.0, float(cfg["d1_retention_base_pct"]) * retention_scale), 2)
    d7_ret = round(min(d1_ret * 0.75, float(cfg["d7_retention_base_pct"]) * retention_scale), 2)
    d30_ret = round(min(d7_ret * 0.75, float(cfg["d30_retention_base_pct"]) * retention_scale), 2)

    wtp_affordability_ratio = (len(pro_intent_evals) / max(len(signup_intent_evals), 1)) if signup_intent_evals else 0.15
    affordability_scale = max(0.35, min(1.35, 0.55 + 0.85 * wtp_affordability_ratio))

    paid_from_activated = activation_rate * float(cfg["activated_trial_to_paid_rate"]) * affordability_scale
    paid_from_unactivated = (1.0 - activation_rate) * float(cfg["unactivated_trial_to_paid_rate"]) * affordability_scale
    signup_to_paid_rate = max(0.015, min(0.18, paid_from_activated + paid_from_unactivated))

    visited_tam_pct = cumulative_reach_pct * aware_to_visit
    signed_up_tam_pct = visited_tam_pct * visitor_to_signup_rate
    shadow_bookmarked_tam_pct = visited_tam_pct * shadow_bookmark_rate
    activated_tam_pct = signed_up_tam_pct * activation_rate
    paid_pro_tam_pct = signed_up_tam_pct * signup_to_paid_rate

    projected_m1_churn_pct = round(
        min(18.0, float(cfg["base_monthly_churn_pct"]) * weighted_churn_mult * (0.85 + 0.08 * mean_tol_count)),
        2,
    )

    # Synthesize real-world community reactions from actual cohort friction distributions
    hb_counts: Counter[str] = Counter()
    tf_counts: Counter[str] = Counter()
    for e in final_evals:
        for hb in e.get("hard_blockers", []):
            hb_counts[hb] += 1
        for tf in e.get("tolerable_frictions", []):
            tf_counts[tf] += 1

    top_hb = hb_counts.most_common(2)
    top_tf = tf_counts.most_common(2)
    real_world_reactions = {
        "show_hn_and_tech_social": (
            "Asks for <10s no-signup sandbox, questions startup longevity (mitigated by RO-Crate/BagIt/runline-export v1), "
            "and scrutinizes closed source & U.S.-only access."
            if not state.get("no_signup_sandbox_ready")
            else "Engages with live sandbox + RO-Crate/BagIt reproducibility exports; residual pushback on U.S.-only & closed source."
        ),
        "r_labrats_and_bench_forums": (
            f"Praises open exports & $180/yr vs GraphPad Prism, but flags {top_tf[0][0] if top_tf else 'desktop/docx friction'} "
            f"and defers migration due to {int(mid_project_lock_rate * 100)}% mid-project lock."
        ),
        "r_biotech_and_industry": (
            f"Stalls at InfoSec/QA ({top_hb[0][0] if top_hb else 'SOC 2 / Part 11'}) and Justin AI IP/sequence triggers; "
            f"subject to {cfg['institutional_procurement_lag_months'][0]}-{cfg['institutional_procurement_lag_months'][1]} mo VRA lag."
            if not state.get("coming_soon_launched")
            else "Begins Lab/Compliance pilots subject to 4-9 month VRA/InfoSec review and Justin IP isolation checks."
        ),
    }

    return {
        "market_profile": market_profile,
        "market_profile_label": cfg["label"],
        "season": effective_season,
        "season_label": season_cfg["label"],
        "no_signup_sandbox_ready": bool(state.get("no_signup_sandbox_ready")),
        "institutional_procurement_lag_months": cfg["institutional_procurement_lag_months"],
        "mid_project_lock_rate_pct": round(mid_project_lock_rate * 100.0, 1),
        "starting_unaided_awareness_pct": start_aware_pct,
        "cumulative_market_reach_pct": cumulative_reach_pct,
        "effective_viral_k_factor": effective_k_factor,
        "funnel_rates": {
            "aware_to_visit_pct": round(aware_to_visit * 100.0, 2),
            "visitor_to_free_or_trial_signup_pct": round(visitor_to_signup_rate * 100.0, 2),
            "visitor_to_shadow_bookmark_pct": round(shadow_bookmark_rate * 100.0, 2),
            "signup_to_activation_pct": round(activation_rate * 100.0, 2),
            "signup_to_paid_pro_pct": round(signup_to_paid_rate * 100.0, 2),
            "projected_month1_logo_churn_pct": projected_m1_churn_pct,
        },
        "retention_curve_pct": {
            "d1": d1_ret,
            "d7": d7_ret,
            "d30": d30_ret,
        },
        "addressable_market_penetration_pct": {
            "reached_or_aware_pct": cumulative_reach_pct,
            "visited_site_pct": round(visited_tam_pct, 3),
            "signed_up_community_or_trial_pct": round(signed_up_tam_pct, 4),
            "shadow_bookmarked_deferred_pct": round(shadow_bookmarked_tam_pct, 4),
            "activated_users_pct": round(activated_tam_pct, 4),
            "paying_individual_pro_pct": round(paid_pro_tam_pct, 4),
        },
        "latent_pmf_if_100pct_aware": {
            "unblocked_cohort_pct": round((len(unblocked_evals) / total) * 100.0, 2),
            "latent_signup_intent_pct": round(latent_signup_share * 100.0, 2),
            "latent_pro_affordability_pct": round(latent_pro_share * 100.0, 2),
        },
        "real_world_reactions": real_world_reactions,
        "channel_mix": channel_mix,
    }
