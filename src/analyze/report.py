"""Cohort summary & simulation metrics analyzer."""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Iterable
import math
from .recommendations import build_recommendations


def _pct_breakdown(counter: Counter[str], total: int) -> dict[str, dict[str, Any]]:
    return {
        key: {"count": count, "pct": round((count / max(total, 1)) * 100.0, 2)}
        for key, count in counter.most_common()
    }


def summarize_cohort(personas: Iterable[dict[str, Any]]) -> dict[str, Any]:
    """Compute demographic, workflow, pricing, policy, and posture distributions."""
    total = 0
    regions: Counter[str] = Counter()
    access_statuses: Counter[str] = Counter()
    career_stages: Counter[str] = Counter()
    disciplines: Counter[str] = Counter()
    institutions: Counter[str] = Counter()
    sectors: Counter[str] = Counter()
    competitor_segments: Counter[str] = Counter()
    preferred_plans: Counter[str] = Counter()
    stances: Counter[str] = Counter()
    gripes: Counter[str] = Counter()
    workflows: Counter[str] = Counter()
    feature_hooks: Counter[str] = Counter()

    policy_sums: defaultdict[str, float] = defaultdict(float)
    open_fmt_sum = 0.0
    wtp_sum = 0.0
    feature_appeal_sum = 0.0
    sector_stats: dict[str, dict[str, Any]] = defaultdict(
        lambda: {
            "count": 0,
            "wtp_sum": 0.0,
            "soc2_sum": 0.0,
            "docx_sum": 0.0,
            "justin_sum": 0.0,
            "open_fmt_sum": 0.0,
            "plans": Counter(),
            "stances": Counter(),
        }
    )

    for p in personas:
        total += 1
        regions[p["location_region"]] += 1
        access_statuses[p["region_access_status"]] += 1
        career_stages[p["career_stage"]] += 1
        disciplines[p["discipline"]] += 1
        institutions[p["institution_type"]] += 1
        sec = p.get("sector", "academic")
        sectors[sec] += 1
        competitor_segments[p["current_tools"].get("competitor_segment", "unspecified")] += 1
        plan = p["pricing_sensitivity"]["preferred_plan"]
        stance = p["standard_setting_posture"]["baseline_adoption_stance"]
        preferred_plans[plan] += 1
        stances[stance] += 1
        for g in p["behavioral_gripes"]:
            gripes[g] += 1
        for wf in p["primary_workflows"]:
            workflows[wf] += 1
        feat_info = p.get("runline_feature_interests", {})
        for hook in feat_info.get("primary_hook_features", []):
            feature_hooks[hook] += 1
        feature_appeal_sum += float(feat_info.get("feature_driven_appeal", 0.0))
        for k, v in p["policy_sensitivities"].items():
            policy_sums[k] += float(v)
        open_fmt = float(p["standard_setting_posture"]["open_format_priority"])
        wtp = float(p["pricing_sensitivity"]["willingness_to_pay_usd_mo"])
        open_fmt_sum += open_fmt
        wtp_sum += wtp

        st = sector_stats[sec]
        st["count"] += 1
        st["wtp_sum"] += wtp
        st["soc2_sum"] += float(p["policy_sensitivities"]["soc2_part11_gxp_blocker"])
        st["docx_sum"] += float(p["policy_sensitivities"]["docx_export_gap_friction"])
        st["justin_sum"] += float(p["policy_sensitivities"]["justin_sensitive_trigger_friction"])
        st["open_fmt_sum"] += open_fmt
        st["plans"][plan] += 1
        st["stances"][stance] += 1

    sector_comparison = {
        sec: {
            "count": st["count"],
            "pct": round((st["count"] / max(total, 1)) * 100.0, 2),
            "mean_wtp_usd_mo": round(st["wtp_sum"] / max(st["count"], 1), 2),
            "mean_soc2_part11_gxp_blocker": round(st["soc2_sum"] / max(st["count"], 1), 3),
            "mean_docx_export_gap_friction": round(st["docx_sum"] / max(st["count"], 1), 3),
            "mean_justin_sensitive_trigger_friction": round(st["justin_sum"] / max(st["count"], 1), 3),
            "mean_open_format_priority": round(st["open_fmt_sum"] / max(st["count"], 1), 3),
            "top_preferred_plan": st["plans"].most_common(1)[0][0] if st["plans"] else None,
            "top_stance": st["stances"].most_common(1)[0][0] if st["stances"] else None,
        }
        for sec, st in sorted(sector_stats.items())
    }

    return {
        "total_personas": total,
        "sector": _pct_breakdown(sectors, total),
        "sector_comparison": sector_comparison,
        "region_access_status": _pct_breakdown(access_statuses, total),
        "location_region": _pct_breakdown(regions, total),
        "career_stage": _pct_breakdown(career_stages, total),
        "discipline": _pct_breakdown(disciplines, total),
        "institution_type": _pct_breakdown(institutions, total),
        "competitor_segment": _pct_breakdown(competitor_segments, total),
        "preferred_plan": _pct_breakdown(preferred_plans, total),
        "baseline_adoption_stance": _pct_breakdown(stances, total),
        "top_behavioral_gripes": gripes.most_common(8),
        "workflow_coverage": _pct_breakdown(workflows, total),
        "top_runline_feature_hooks": _pct_breakdown(feature_hooks, total),
        "mean_feature_driven_appeal": round(feature_appeal_sum / max(total, 1), 3),
        "mean_policy_sensitivities": {
            k: round(v / max(total, 1), 3) for k, v in policy_sums.items()
        },
        "mean_open_format_priority": round(open_fmt_sum / max(total, 1), 3),
        "mean_willingness_to_pay_usd_mo": round(wtp_sum / max(total, 1), 2),
    }


def _aggregate_segment_stats(
    evals: list[dict[str, Any]],
    total_cohort: int,
    key_fn,
) -> dict[str, dict[str, Any]]:
    groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for ev in evals:
        groups[str(key_fn(ev))].append(ev)

    out: dict[str, dict[str, Any]] = {}
    for key, rows in sorted(groups.items(), key=lambda item: -len(item[1])):
        n = len(rows)
        signups = sum(
            1 for r in rows if r["signup_intent"] in ("trial_or_pro_intent", "community_free_signup")
        )
        pro = sum(1 for r in rows if r["pro_conversion_intent"])
        blocked = sum(1 for r in rows if r["signup_intent"] == "blocked_bounce")
        wait = sum(1 for r in rows if r["signup_intent"] == "wait_and_see")
        objs = Counter(r["top_objection"] for r in rows if r.get("top_objection") and r["top_objection"] != "none")
        out[key] = {
            "count": n,
            "pct": round((n / max(total_cohort, 1)) * 100.0, 2),
            "signup_intent_rate_pct": round((signups / max(n, 1)) * 100.0, 2),
            "pro_conversion_intent_pct": round((pro / max(n, 1)) * 100.0, 2),
            "blocked_or_bounce_rate_pct": round((blocked / max(n, 1)) * 100.0, 2),
            "wait_and_see_rate_pct": round((wait / max(n, 1)) * 100.0, 2),
            "mean_opinion_score": round(sum(float(r["opinion_score"]) for r in rows) / max(n, 1), 3),
            "mean_standard_belief": round(sum(float(r["standard_belief"]) for r in rows) / max(n, 1), 3),
            "mean_rating_1_10": round(
                sum(float(r.get("scorecard_1_10", {}).get("overall_rating_1_10", 5.0)) for r in rows) / max(n, 1),
                2,
            ),
            "top_objection": objs.most_common(1)[0][0] if objs else "none",
        }
    return out


def _aggregate_stage_by_discipline(
    evals: list[dict[str, Any]],
    total_cohort: int,
) -> dict[str, dict[str, dict[str, Any]]]:
    by_stage: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for ev in evals:
        by_stage[str(ev.get("career_stage", "unknown"))].append(ev)

    matrix: dict[str, dict[str, dict[str, Any]]] = {}
    for stage, stage_rows in sorted(by_stage.items()):
        matrix[stage] = _aggregate_segment_stats(
            stage_rows,
            total_cohort,
            lambda r: r.get("discipline", "unknown"),
        )
    return matrix


def _aggregate_scorecard_1_10(evals: list[dict[str, Any]]) -> dict[str, Any]:
    total = max(len(evals), 1)
    overall_vals: list[float] = []
    dim_sums: defaultdict[str, float] = defaultdict(float)
    feat_sums: defaultdict[str, float] = defaultdict(float)
    sector_vals: dict[str, list[float]] = defaultdict(list)
    comp_stats: dict[str, dict[str, Any]] = defaultdict(
        lambda: {"count": 0, "runline_sum": 0.0, "incumbent_sum": 0.0, "delta_sum": 0.0}
    )
    buckets = {"1_to_3_poor_or_blocked": 0, "4_to_6_mixed_waitlist": 0, "7_to_8_strong_fit": 0, "9_to_10_advocate": 0}

    for ev in evals:
        sc = ev.get("scorecard_1_10") or {}
        if not sc:
            continue
        ov = float(sc["overall_rating_1_10"])
        overall_vals.append(ov)
        sector_vals[ev.get("sector", "academic")].append(ov)
        if ov < 4.0:
            buckets["1_to_3_poor_or_blocked"] += 1
        elif ov < 7.0:
            buckets["4_to_6_mixed_waitlist"] += 1
        elif ov < 8.5:
            buckets["7_to_8_strong_fit"] += 1
        else:
            buckets["9_to_10_advocate"] += 1

        for k, v in sc.get("dimension_ratings_1_10", {}).items():
            dim_sums[k] += float(v)
        for k, v in sc.get("feature_ratings_1_10", {}).items():
            feat_sums[k] += float(v)

        cs = comp_stats[ev["competitor_label"]]
        cs["count"] += 1
        cs["runline_sum"] += float(sc["dimension_ratings_1_10"]["competitor_comparison_rating"])
        cs["incumbent_sum"] += float(sc["incumbent_baseline_rating_1_10"])
        cs["delta_sum"] += float(sc["net_switch_advantage_1_10"])

    n = max(len(overall_vals), 1)
    vs_stack = {}
    for label, cs in sorted(comp_stats.items()):
        c = max(cs["count"], 1)
        vs_stack[label] = {
            "cohort_count": cs["count"],
            "runline_rating_1_10": round(cs["runline_sum"] / c, 2),
            "incumbent_rating_1_10": round(cs["incumbent_sum"] / c, 2),
            "net_switch_advantage": round(cs["delta_sum"] / c, 2),
        }

    return {
        "overall_mean_1_10": round(sum(overall_vals) / n, 2),
        "rating_distribution_pct": {
            k: round((v / total) * 100.0, 2) for k, v in buckets.items()
        },
        "dimension_ratings_1_10": {k: round(v / n, 2) for k, v in dim_sums.items()},
        "feature_ratings_1_10": {
            k: round(v / n, 2)
            for k, v in sorted(feat_sums.items(), key=lambda kv: -kv[1])
        },
        "sector_ratings_1_10": {
            sec: round(sum(vals) / max(len(vals), 1), 2)
            for sec, vals in sorted(sector_vals.items())
        },
        "vs_current_stack_1_10": vs_stack,
    }


def analyze_simulation(sim_result: dict[str, Any]) -> dict[str, Any]:
    """Aggregate conversion, hard-blocker vs tolerable-friction, polarization, and standard metrics."""
    evals = sim_result["final_cohort_evaluations"]
    total = len(evals)

    intent_counts: Counter[str] = Counter()
    tier_counts: Counter[str] = Counter()
    objection_counts: Counter[str] = Counter()
    hard_blocker_counts: Counter[str] = Counter()
    tolerable_friction_counts: Counter[str] = Counter()
    final_action_counts: Counter[str] = Counter()
    competitor_outcomes: dict[str, Counter[str]] = defaultdict(Counter)

    pro_converts = 0
    standard_supporters = 0
    retained_count = 0
    credit_wall_hits = 0
    credit_wall_upgrades = 0
    justin_trigger_users = 0
    opinion_values: list[float] = []
    std_belief_sum = 0.0
    inertia_sum = 0.0

    for ev in evals:
        intent_counts[ev["signup_intent"]] += 1
        tier_counts[ev.get("evaluated_tier", "unknown")] += 1
        final_action_counts[ev.get("action", "unknown")] += 1
        if ev["pro_conversion_intent"]:
            pro_converts += 1
        if ev["standard_belief"] >= 0.62:
            standard_supporters += 1
        if ev.get("status_quo_retained"):
            retained_count += 1
        if ev.get("hit_credit_wall"):
            credit_wall_hits += 1
            if ev.get("credit_wall_upgraded"):
                credit_wall_upgrades += 1
        if ev.get("justin_trigger_hits", 0) > 0:
            justin_trigger_users += 1
        op = float(ev["opinion_score"])
        opinion_values.append(op)
        std_belief_sum += float(ev["standard_belief"])
        inertia_sum += float(ev.get("belief_inertia", 0.6))
        for hb in ev.get("hard_blockers", []):
            hard_blocker_counts[hb] += 1
        for tf in ev.get("tolerable_frictions", []):
            tolerable_friction_counts[tf] += 1
        for obj in ev["active_objections"]:
            objection_counts[obj] += 1
        competitor_outcomes[ev["competitor_label"]][ev["competitor_outcome"]] += 1

    mean_opinion = sum(opinion_values) / max(total, 1)
    variance = sum((x - mean_opinion) ** 2 for x in opinion_values) / max(total, 1)
    opinion_std = round(math.sqrt(variance), 3)
    share_bullish = sum(1 for x in opinion_values if x >= 0.60) / max(total, 1)
    share_bearish = sum(1 for x in opinion_values if x <= 0.40) / max(total, 1)
    bimodal_disagreement = round(min(share_bullish, share_bearish) * 2.0, 3)

    round_actions: Counter[str] = Counter()
    round_flips = 0
    round_retained = 0
    round_logs = sim_result["round_logs"]
    for r in round_logs:
        for act, cnt in r.get("action_counts", {}).items():
            round_actions[act] += cnt
        round_flips += int(r.get("stance_flips", 0))
        round_retained += int(r.get("status_quo_retained", 0))

    signup_eligible = intent_counts["trial_or_pro_intent"] + intent_counts["community_free_signup"]
    opinion_trajectory = [
        {
            "round": r["round"],
            "mean_opinion": r["round_mean_opinion"],
            "feed_post_sentiment": r.get("feed_post_sentiment", r["round_mean_opinion"]),
            "mean_standard_belief": r["round_mean_standard_belief"],
            "action_counts": r.get("action_counts", {}),
            "shocks_applied": r["shocks_applied"],
        }
        for r in round_logs
    ]

    competitor_summary = {}
    for comp, counts in sorted(competitor_outcomes.items()):
        comp_total = sum(counts.values())
        competitor_summary[comp] = {
            "cohort_count": comp_total,
            "win_pct": round((counts["win_over_incumbent"] / max(comp_total, 1)) * 100.0, 1),
            "hybrid_pct": round((counts["hybrid_coexist"] / max(comp_total, 1)) * 100.0, 1),
            "lose_pct": round((counts["lose_to_incumbent"] / max(comp_total, 1)) * 100.0, 1),
        }

    std_pct = round((standard_supporters / max(total, 1)) * 100.0, 2)
    if std_pct >= 55.0:
        standard_verdict = "credible_emerging_standard"
    elif std_pct >= 35.0:
        standard_verdict = "niche_reproducibility_standard_with_blockers"
    else:
        standard_verdict = "blocked_from_broad_standard_status_yet"

    total_round_obs = max(round_flips + round_retained, 1)
    total_round_actions = max(sum(round_actions.values()), 1)

    scorecard = _aggregate_scorecard_1_10(evals)

    analysis: dict[str, Any] = {
        "cohort_size": total,
        "active_shocks": sim_result["config"]["final_active_shocks"],
        "seed_brief": sim_result.get("seed_brief", {}),
        "metrics": {
            "overall_rating_1_10": scorecard["overall_mean_1_10"],
            "signup_intent_rate_pct": round((signup_eligible / max(total, 1)) * 100.0, 2),
            "trial_or_pro_conversion_intent_pct": round((pro_converts / max(total, 1)) * 100.0, 2),
            "blocked_or_bounce_rate_pct": round(
                (intent_counts["blocked_bounce"] / max(total, 1)) * 100.0, 2
            ),
            "wait_and_see_rate_pct": round(
                (intent_counts["wait_and_see"] / max(total, 1)) * 100.0, 2
            ),
            "mean_opinion_score": round(mean_opinion, 3),
            "opinion_polarization_std": opinion_std,
            "bimodal_disagreement_index": bimodal_disagreement,
            "mean_belief_inertia": round(inertia_sum / max(total, 1), 3),
            "status_quo_retention_rate_pct": round((round_retained / total_round_obs) * 100.0, 2),
            "final_status_quo_retained_pct": round((retained_count / max(total, 1)) * 100.0, 2),
            "mean_standard_belief": round(std_belief_sum / max(total, 1), 3),
            "scientific_standard_supporter_pct": std_pct,
            "scientific_standard_verdict": standard_verdict,
            "credit_wall_hits_pct": round((credit_wall_hits / max(total, 1)) * 100.0, 2),
            "credit_wall_upgrade_rate_pct": round(
                (credit_wall_upgrades / max(credit_wall_hits, 1)) * 100.0 if credit_wall_hits else 0.0,
                2,
            ),
            "justin_trigger_events_pct": round((justin_trigger_users / max(total, 1)) * 100.0, 2),
        },
        "signup_intent_breakdown": _pct_breakdown(intent_counts, total),
        "evaluated_tier_breakdown": _pct_breakdown(tier_counts, total),
        "round_action_distribution": _pct_breakdown(round_actions, total_round_actions),
        "final_action_distribution": _pct_breakdown(final_action_counts, total),
        "segment_breakdowns": {
            "by_sector": _aggregate_segment_stats(evals, total, lambda r: r.get("sector", "academic")),
            "by_career_stage": _aggregate_segment_stats(evals, total, lambda r: r.get("career_stage", "unknown")),
            "by_discipline": _aggregate_segment_stats(evals, total, lambda r: r.get("discipline", "unknown")),
            "by_institution_type": _aggregate_segment_stats(evals, total, lambda r: r.get("institution_type", "unknown")),
            "by_competitor_segment": _aggregate_segment_stats(evals, total, lambda r: r.get("competitor_segment", "unknown")),
            "by_adoption_topology": _aggregate_segment_stats(evals, total, lambda r: r.get("adoption_topology", "unknown")),
            "by_career_stage_x_discipline": _aggregate_stage_by_discipline(evals, total),
        },
        "hard_blockers": [
            {"blocker": k, "count": c, "pct": round((c / max(total, 1)) * 100.0, 2)}
            for k, c in hard_blocker_counts.most_common()
        ],
        "tolerable_frictions": [
            {"friction": k, "count": c, "pct": round((c / max(total, 1)) * 100.0, 2)}
            for k, c in tolerable_friction_counts.most_common()
        ],
        "top_objections": [
            {"objection": k, "count": c, "pct": round((c / max(total, 1)) * 100.0, 2)}
            for k, c in objection_counts.most_common(10)
        ],
        "competitor_comparisons": competitor_summary,
        "runline_scorecard_1_10": scorecard,
        "round_trajectory": opinion_trajectory,
        "market_launch_funnel": sim_result.get("market_launch_funnel", {}),
        "social_feed_summary": sim_result.get("social_feed_summary", {}),
    }
    analysis["recommendations"] = build_recommendations(analysis)
    return analysis


def _stat_summary(values: list[float]) -> dict[str, float]:
    n = len(values)
    mean = sum(values) / max(n, 1)
    std = math.sqrt(sum((v - mean) ** 2 for v in values) / max(n, 1))
    lo = min(values)
    hi = max(values)
    return {
        "mean": round(mean, 3),
        "std": round(std, 3),
        "min": round(lo, 3),
        "max": round(hi, 3),
        "spread": round(hi - lo, 3),
    }


def analyze_ensemble(ensemble_result: dict[str, Any]) -> dict[str, Any]:
    """Aggregate multi-seed simulation runs with cross-seed spread & disagreement metrics."""
    per_run_analyses = [analyze_simulation(r) for r in ensemble_result["runs"]]
    metric_keys = (
        "overall_rating_1_10",
        "signup_intent_rate_pct",
        "trial_or_pro_conversion_intent_pct",
        "blocked_or_bounce_rate_pct",
        "wait_and_see_rate_pct",
        "mean_opinion_score",
        "opinion_polarization_std",
        "bimodal_disagreement_index",
        "status_quo_retention_rate_pct",
        "scientific_standard_supporter_pct",
    )
    metric_distributions = {
        key: _stat_summary([float(a["metrics"][key]) for a in per_run_analyses])
        for key in metric_keys
    }

    action_keys = ("lurk", "read", "post", "exit")
    action_spread = {}
    for act in action_keys:
        vals = [
            float(a["round_action_distribution"].get(act, {}).get("pct", 0.0))
            for a in per_run_analyses
        ]
        action_spread[act] = _stat_summary(vals)

    market_funnel_distributions: dict[str, dict[str, float]] = {}
    if per_run_analyses and per_run_analyses[0].get("market_launch_funnel"):
        market_funnel_distributions = {
            "cumulative_market_reach_pct": _stat_summary(
                [float(a["market_launch_funnel"]["cumulative_market_reach_pct"]) for a in per_run_analyses]
            ),
            "effective_viral_k_factor": _stat_summary(
                [float(a["market_launch_funnel"]["effective_viral_k_factor"]) for a in per_run_analyses]
            ),
            "visitor_to_free_or_trial_signup_pct": _stat_summary(
                [float(a["market_launch_funnel"]["funnel_rates"]["visitor_to_free_or_trial_signup_pct"]) for a in per_run_analyses]
            ),
            "signup_to_activation_pct": _stat_summary(
                [float(a["market_launch_funnel"]["funnel_rates"]["signup_to_activation_pct"]) for a in per_run_analyses]
            ),
            "signup_to_paid_pro_pct": _stat_summary(
                [float(a["market_launch_funnel"]["funnel_rates"]["signup_to_paid_pro_pct"]) for a in per_run_analyses]
            ),
            "paying_individual_pro_tam_pct": _stat_summary(
                [float(a["market_launch_funnel"]["addressable_market_penetration_pct"]["paying_individual_pro_pct"]) for a in per_run_analyses]
            ),
        }

    return {
        "ensemble_seeds": ensemble_result["ensemble_seeds"],
        "run_count": len(per_run_analyses),
        "cohort_size_per_run": per_run_analyses[0]["cohort_size"] if per_run_analyses else 0,
        "active_shocks": per_run_analyses[0]["active_shocks"] if per_run_analyses else [],
        "metric_distributions": metric_distributions,
        "action_distribution_pct": action_spread,
        "market_funnel_distributions": market_funnel_distributions,
        "per_seed_summaries": [
            {
                "seed": seed,
                "metrics": a["metrics"],
            }
            for seed, a in zip(ensemble_result["ensemble_seeds"], per_run_analyses)
        ],
        "recommendations": per_run_analyses[0].get("recommendations", {}) if per_run_analyses else {},
        "reference_run_analysis": per_run_analyses[0] if per_run_analyses else {},
    }


def format_report_markdown(analysis: dict[str, Any]) -> str:
    """Format simulation analysis into a clean Markdown summary."""
    m = analysis["metrics"]
    shocks = ", ".join(analysis["active_shocks"]) if analysis["active_shocks"] else "None (baseline Runline posture)"
    lines = [
        "# Runline Simulator Evaluation Report",
        f"- **Cohort Size:** {analysis['cohort_size']}",
        f"- **Active Shocks / Interventions:** {shocks}",
    ]
    brief = analysis.get("seed_brief") or {}
    if brief.get("provided"):
        lines.extend(
            [
                f"- **Seed Content / Report:** `{brief.get('title')}` ({brief.get('word_count', 0)} words)",
                f"- **Claims Detected From Report:** {', '.join(brief.get('inferred_shocks') or ['none (baseline posture)'])}",
            ]
        )
    lines.extend(
        [
            "",
            "## Conversion, Inertia & Polarization Metrics",
        f"- **Runline Overall Rating (1-10):** {m.get('overall_rating_1_10')}/10",
        f"- **Overall Signup Intent (Community or Pro Trial):** {m['signup_intent_rate_pct']}%",
        f"- **Trial -> Individual Pro Conversion Intent:** {m['trial_or_pro_conversion_intent_pct']}%",
        f"- **Blocked / Bounce Rate:** {m['blocked_or_bounce_rate_pct']}%",
        f"- **Wait-and-See Rate:** {m['wait_and_see_rate_pct']}%",
        f"- **Mean Belief Inertia:** {m['mean_belief_inertia']} | **Status-Quo Retention (per round):** {m['status_quo_retention_rate_pct']}%",
        f"- **Cohort Polarization (Opinion Std):** {m['opinion_polarization_std']} | **Bimodal Disagreement Index:** {m['bimodal_disagreement_index']}",
        f"- **Usage Events:** Credit Wall Hits {m.get('credit_wall_hits_pct', 0.0)}% (Upgrade Rate {m.get('credit_wall_upgrade_rate_pct', 0.0)}%) | Justin Trigger Events {m.get('justin_trigger_events_pct', 0.0)}%",
        f"- **Scientific Standard Supporters (`runline-export v1` / RO-Crate / BagIt / Certs):** "
        f"{m['scientific_standard_supporter_pct']}% (`{m['scientific_standard_verdict']}`)",
        "",
        "## Participation Actions Across Rounds",
        ]
    )
    for act, stats in analysis.get("round_action_distribution", {}).items():
        lines.append(f"- `{act}`: {stats['count']} ({stats['pct']}%)")

    lines.extend(["", "## Hard Blockers (Non-Negotiable Gates)"])
    for item in analysis.get("hard_blockers", []):
        lines.append(f"- `{item['blocker']}`: {item['count']} ({item['pct']}%)")

    lines.extend(["", "## Tolerable Frictions"])
    for item in analysis.get("tolerable_frictions", [])[:7]:
        lines.append(f"- `{item['friction']}`: {item['count']} ({item['pct']}%)")

    lines.extend(["", "## Segment Breakdowns (Sector, Career Stage, Discipline & Non-Competitors)"])
    segs = analysis.get("segment_breakdowns", {})
    for sec, stats in segs.get("by_sector", {}).items():
        lines.append(
            f"- **Sector `{sec}`** (n={stats['count']}, {stats['pct']}%): "
            f"Signup {stats['signup_intent_rate_pct']}% | Pro {stats['pro_conversion_intent_pct']}% | "
            f"Blocked {stats['blocked_or_bounce_rate_pct']}% | TopObj={stats['top_objection']}"
        )
    for stage, stats in segs.get("by_career_stage", {}).items():
        lines.append(
            f"- **Role `{stage}`** (n={stats['count']}, {stats['pct']}%): "
            f"Signup {stats['signup_intent_rate_pct']}% | Pro {stats['pro_conversion_intent_pct']}% | "
            f"Blocked {stats['blocked_or_bounce_rate_pct']}% | TopObj={stats['top_objection']}"
        )
    for disc, stats in segs.get("by_discipline", {}).items():
        lines.append(
            f"- **Field `{disc}`** (n={stats['count']}, {stats['pct']}%): "
            f"Signup {stats['signup_intent_rate_pct']}% | Pro {stats['pro_conversion_intent_pct']}% | "
            f"Blocked {stats['blocked_or_bounce_rate_pct']}% | TopObj={stats['top_objection']}"
        )
    for cseg, stats in segs.get("by_competitor_segment", {}).items():
        lines.append(
            f"- **Stack `{cseg}`** (n={stats['count']}, {stats['pct']}%): "
            f"Signup {stats['signup_intent_rate_pct']}% | Pro {stats['pro_conversion_intent_pct']}% | "
            f"Blocked {stats['blocked_or_bounce_rate_pct']}%"
        )
    for topo, stats in segs.get("by_adoption_topology", {}).items():
        lines.append(
            f"- **Topology `{topo}`** (n={stats['count']}, {stats['pct']}%): "
            f"Signup {stats['signup_intent_rate_pct']}% | Pro {stats['pro_conversion_intent_pct']}% | "
            f"Blocked {stats['blocked_or_bounce_rate_pct']}%"
        )

    matrix = segs.get("by_career_stage_x_discipline", {})
    if matrix:
        lines.extend(["", "### Role x Field Distribution Highlights"])
        for stage in (
            "pi_faculty",
            "postdoc",
            "phd_student",
            "lab_tech_manager",
            "undergrad",
            "statistician_data_analyst",
            "industry_biotech_researcher",
        ):
            fields = matrix.get(stage, {})
            if not fields:
                continue
            top_cells = [
                f"{disc} (n={st['count']}, signup={st['signup_intent_rate_pct']}%, blocked={st['blocked_or_bounce_rate_pct']}%)"
                for disc, st in list(fields.items())[:3]
            ]
            lines.append(f"- **`{stage}`:** " + "; ".join(top_cells))

    lines.extend(["", "## Competitor Comparisons"])
    for comp, stats in analysis["competitor_comparisons"].items():
        lines.append(
            f"- **{comp}** (n={stats['cohort_count']}): "
            f"Win {stats['win_pct']}% | Hybrid {stats['hybrid_pct']}% | Lose {stats['lose_pct']}%"
        )

    sc = analysis.get("runline_scorecard_1_10") or {}
    if sc:
        lines.extend(
            [
                "",
                f"## Runline 1-10 Benchmark Scorecard (Overall: {sc.get('overall_mean_1_10')}/10)",
                f"- **By Sector:** {sc.get('sector_ratings_1_10')}",
                f"- **Distribution (%):** {sc.get('rating_distribution_pct')}",
                "- **Dimensions (1-10):** "
                + ", ".join(f"`{k}`={v}" for k, v in sc.get("dimension_ratings_1_10", {}).items()),
                "- **Feature Pillars (1-10):** "
                + ", ".join(f"`{k}`={v}" for k, v in sc.get("feature_ratings_1_10", {}).items()),
                "### Head-to-Head vs. What Researchers Use Right Now (1-10)",
            ]
        )
        for stack, st in sc.get("vs_current_stack_1_10", {}).items():
            lines.append(
                f"- **{stack}** (n={st['cohort_count']}): Runline {st['runline_rating_1_10']}/10 vs. "
                f"Incumbent {st['incumbent_rating_1_10']}/10 (net `{st['net_switch_advantage']:+.2f}`)"
            )

    lines.extend(["", "## Round Trajectory"])
    for r in analysis["round_trajectory"]:
        shock_note = f" | shocks={','.join(r['shocks_applied'])}" if r["shocks_applied"] else ""
        lines.append(
            f"- Round {r['round']}: opinion={r['mean_opinion']} | "
            f"feed_post_sentiment={r.get('feed_post_sentiment')} | "
            f"standard_belief={r['mean_standard_belief']}{shock_note}"
        )

    funnel = analysis.get("market_launch_funnel") or {}
    if funnel:
        fr = funnel["funnel_rates"]
        ret = funnel.get("retention_curve_pct", {})
        tam = funnel["addressable_market_penetration_pct"]
        react = funnel.get("real_world_reactions", {})
        lines.extend(
            [
                "",
                f"## Real-World Launch Traction ({funnel['market_profile']} | season={funnel.get('season')})",
                f"- **Starting Unaided Awareness:** {funnel['starting_unaided_awareness_pct']}% -> **Cumulative Reach:** {funnel['cumulative_market_reach_pct']}% (K-factor={funnel['effective_viral_k_factor']})",
                f"- **Mid-Project Lock Deferral:** {funnel.get('mid_project_lock_rate_pct')}% | **Institutional VRA Lag:** {funnel.get('institutional_procurement_lag_months')} months",
                f"- **Funnel Conversion:** Aware->Visit {fr['aware_to_visit_pct']}% | Visitor->Signup {fr['visitor_to_free_or_trial_signup_pct']}% | Shadow Bookmark {fr.get('visitor_to_shadow_bookmark_pct')}% | Activation {fr['signup_to_activation_pct']}% | Signup->Paid Pro {fr['signup_to_paid_pro_pct']}%",
                f"- **Retention Curve:** D1 {ret.get('d1')}% -> D7 {ret.get('d7')}% -> D30 {ret.get('d30')}% | M1 Churn {fr['projected_month1_logo_churn_pct']}%",
                f"- **Total Addressable Market (TAM) Penetration:** Visited {tam['visited_site_pct']}% | Signed Up {tam['signed_up_community_or_trial_pct']}% | Shadow Bookmarked {tam.get('shadow_bookmarked_deferred_pct')}% | Activated {tam['activated_users_pct']}% | Paying Pro {tam['paying_individual_pro_pct']}%",
                f"- **Show HN / Social Reaction:** {react.get('show_hn_and_tech_social', '')}",
                f"- **r/labrats & Bench Reaction:** {react.get('r_labrats_and_bench_forums', '')}",
                f"- **Biotech / Industry Reaction:** {react.get('r_biotech_and_industry', '')}",
            ]
        )

    feed = analysis.get("social_feed_summary") or {}
    if feed:
        lines.extend(
            [
                "",
                "## OASIS-Style Social Feed & Word-of-Mouth Debates",
                f"- **Posts:** {feed.get('total_posts', 0)} | **Replies:** {feed.get('total_replies', 0)} | "
                f"**Upvotes:** {feed.get('total_upvotes', 0)} | **Downvotes:** {feed.get('total_downvotes', 0)} | "
                f"**Follow Edges Formed:** {feed.get('follow_edges_formed', 0)} | "
                f"**LLM-Generated Turns:** {feed.get('llm_generated_turns', 0)}",
            ]
        )
        for th in feed.get("top_debated_threads", [])[:3]:
            lines.append(
                f"- **[{th['post_id']}] {th['author_name']} ({th['author_role']}, {th['author_sector']}, "
                f"up={th['upvotes']}, down={th['downvotes']}, replies={len(th['replies'])}):** {th['content']}"
            )
            for rep in th.get("replies", [])[:2]:
                lines.append(
                    f"  - *Reply ({rep['author_name']}, {rep['author_role']}):* {rep['content']}"
                )

    recs = analysis.get("recommendations") or {}
    if recs:
        lines.extend(["", "## Product Recommendations & What to Add Next"])
        actions = recs.get("prioritized_actions") or []
        if actions:
            for item in actions:
                shock_note = f" | test_shock=`{item['suggested_shock']}`" if item.get("suggested_shock") else ""
                lines.append(
                    f"- **[{item['priority']}] {item['title']}** "
                    f"(impact={item['impact_score']}, affected={item['affected_cohort_pct']}%{shock_note}): "
                    f"{item['what_to_add']} *Evidence:* {item['evidence']}"
                )
        else:
            lines.append("- No critical unaddressed blockers or high-volume friction triggers remain in this configuration.")

        weak_f = recs.get("weakest_feature_pillars") or []
        strong_f = recs.get("strongest_feature_pillars") or []
        if weak_f or strong_f:
            lines.append(
                "- **Lowest-Rated Feature Pillars (prioritize UX/depth):** "
                + ", ".join(f"`{f['feature']}`={f['rating_1_10']}/10" for f in weak_f)
            )
            lines.append(
                "- **Highest-Rated Feature Pillars (lead GTM messaging with):** "
                + ", ".join(f"`{f['feature']}`={f['rating_1_10']}/10" for f in strong_f)
            )
        wedges = recs.get("strongest_competitive_wedges") or []
        hardest = recs.get("hardest_competitive_matchups") or []
        if wedges:
            lines.append(
                "- **Strongest Replacement Wedges:** "
                + "; ".join(f"{w['stack']} (`{w['net_advantage']:+.2f}`)" for w in wedges)
            )
        if hardest:
            lines.append(
                "- **Hardest Incumbents to Displace:** "
                + "; ".join(f"{h['stack']} (`{h['net_advantage']:+.2f}`)" for h in hardest)
            )
        gtm = recs.get("segment_gtm_focus") or {}
        if gtm.get("best_converting_sector") and gtm.get("most_blocked_sector"):
            bsec = gtm["best_converting_sector"]
            msec = gtm["most_blocked_sector"]
            lines.append(
                f"- **GTM Segment Split:** Best beachhead=`{bsec['sector']}` "
                f"(signup={bsec['signup_intent_rate_pct']}%, Pro={bsec['pro_conversion_intent_pct']}%, rating={bsec['mean_rating_1_10']}/10); "
                f"most gated=`{msec['sector']}` (blocked={msec['blocked_or_bounce_rate_pct']}%, top_objection=`{msec['top_objection']}`)."
            )
        if recs.get("suggested_shock_schedule"):
            lines.append(
                f"- **Suggested Next Counterfactual Schedule:** `--shock-schedule \"{recs['suggested_shock_schedule']}\"`"
            )
    return "\n".join(lines)


def format_ensemble_markdown(ensemble_analysis: dict[str, Any]) -> str:
    """Format multi-seed ensemble analysis with cross-seed spread and disagreement metrics."""
    md = ensemble_analysis["metric_distributions"]
    shocks = ", ".join(ensemble_analysis["active_shocks"]) if ensemble_analysis["active_shocks"] else "None (baseline Runline posture)"
    lines = [
        "# Runline Simulator Multi-Seed Ensemble Report",
        f"- **Seeds:** {ensemble_analysis['ensemble_seeds']} (n={ensemble_analysis['run_count']} runs)",
        f"- **Evaluated Pool per Run:** {ensemble_analysis['cohort_size_per_run']}",
        f"- **Active Shocks:** {shocks}",
        "",
        "## Cross-Seed Mean +/- Std (and Min-Max Spread)",
    ]
    for key, stats in md.items():
        lines.append(
            f"- `{key}`: mean={stats['mean']} +/- {stats['std']} "
            f"(min={stats['min']}, max={stats['max']}, spread={stats['spread']})"
        )
    lines.extend(["", "## Action Mix Across Seeds (%)"])
    for act, stats in ensemble_analysis["action_distribution_pct"].items():
        lines.append(f"- `{act}`: {stats['mean']}% +/- {stats['std']}% (spread={stats['spread']}%)")

    mfd = ensemble_analysis.get("market_funnel_distributions") or {}
    if mfd:
        lines.extend(["", "## Real-World Launch Funnel Across Seeds"])
        for key, stats in mfd.items():
            lines.append(
                f"- `{key}`: mean={stats['mean']} +/- {stats['std']} (spread={stats['spread']})"
            )

    recs = ensemble_analysis.get("recommendations") or {}
    actions = recs.get("prioritized_actions") or []
    if actions:
        lines.extend(["", "## Top Recommended Product Additions & Fixes (From Reference Seed)"])
        for item in actions[:5]:
            lines.append(
                f"- **[{item['priority']}] {item['title']}** (impact={item['impact_score']}, affected={item['affected_cohort_pct']}%): "
                f"{item['what_to_add']}"
            )
        if recs.get("suggested_shock_schedule"):
            lines.append(
                f"- **Suggested Next Counterfactual Schedule:** `--shock-schedule \"{recs['suggested_shock_schedule']}\"`"
            )
    return "\n".join(lines)
