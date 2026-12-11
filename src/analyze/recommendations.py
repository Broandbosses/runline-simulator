"""Actionable product recommendations and roadmap prioritization from simulation telemetry."""

from __future__ import annotations

from typing import Any


def _priority_rank(score: float) -> str:
    if score >= 35.0:
        return "P0_critical"
    if score >= 18.0:
        return "P1_high"
    if score >= 8.0:
        return "P2_medium"
    return "P3_polish"


def build_recommendations(analysis: dict[str, Any]) -> dict[str, Any]:
    """Synthesize prioritized features to add, UX fixes, GTM wedges, and next shock tests."""
    active_shocks = set(analysis.get("active_shocks", []))
    metrics = analysis.get("metrics", {})
    scorecard = analysis.get("runline_scorecard_1_10") or {}
    funnel = analysis.get("market_launch_funnel") or {}
    segs = analysis.get("segment_breakdowns") or {}

    blocker_pcts = {b["blocker"]: float(b["pct"]) for b in analysis.get("hard_blockers", [])}
    friction_pcts = {f["friction"]: float(f["pct"]) for f in analysis.get("tolerable_frictions", [])}

    items: list[dict[str, Any]] = []

    def _add_item(
        *,
        rec_id: str,
        category: str,
        title: str,
        impact_score: float,
        affected_pct: float,
        evidence: str,
        what_to_add: str,
        suggested_shock: str | None = None,
    ) -> None:
        items.append(
            {
                "id": rec_id,
                "priority": _priority_rank(impact_score),
                "impact_score": round(impact_score, 1),
                "category": category,
                "title": title,
                "affected_cohort_pct": round(affected_pct, 2),
                "evidence": evidence,
                "what_to_add": what_to_add,
                "suggested_shock": suggested_shock,
            }
        )

    # 1. Hard-blocker driven roadmap items
    geo_pct = blocker_pcts.get("us_only_geo_block", 0.0)
    if geo_pct > 0.0 and "lift_geo_block" not in active_shocks:
        _add_item(
            rec_id="lift_geo_block_gdpr",
            category="market_access",
            title="Lift EU/EEA/UK/CH geo-block with GDPR DPA & EU data residency",
            impact_score=min(100.0, geo_pct * 1.9 + 6.0),
            affected_pct=geo_pct,
            evidence=f"{geo_pct}% of evaluated researchers hit a hard regional bounce (`us_only_geo_block`).",
            what_to_add=(
                "Enable EU/UK/CH signups, publish GDPR Data Processing Addendum + SCCs, and add EU region storage "
                "for RO-Crate/ELN bundles to capture European FAIR/eLabFTW/RSpace demand."
            ),
            suggested_shock="lift_geo_block",
        )

    soc2_pct = blocker_pcts.get("no_soc2_part11_gxp", 0.0)
    tier_req_pct = blocker_pcts.get("coming_soon_team_tiers_required", 0.0)
    tier_pref_pct = friction_pcts.get("coming_soon_team_tiers_preferred", 0.0)
    if (soc2_pct > 0.0 or tier_req_pct > 0.0 or tier_pref_pct >= 12.0) and (
        "launch_lab_and_compliance_tiers" not in active_shocks
    ):
        combined_pct = max(soc2_pct, tier_req_pct) + 0.35 * tier_pref_pct
        _add_item(
            rec_id="launch_lab_tiers_and_soc2",
            category="monetization_and_compliance",
            title="Ship Lab / Lab Pro / Compliance tiers + SOC 2 Type II & 21 CFR Part 11",
            impact_score=min(100.0, combined_pct * 1.65 + 8.0),
            affected_pct=max(soc2_pct, tier_req_pct),
            evidence=(
                f"`no_soc2_part11_gxp`={soc2_pct}%, `coming_soon_team_tiers_required`={tier_req_pct}%, "
                f"`coming_soon_team_tiers_preferred`={tier_pref_pct}%."
            ),
            what_to_add=(
                "Launch self-serve P-card Lab workspaces ($2k-$6k/yr packs with RBAC & shared protocol libraries) "
                "immediately for academic PIs & seed biotechs, while completing SOC 2 Type II + Part 11 e-signatures "
                "to unlock commercial biotech/pharma budgets."
            ),
            suggested_shock="launch_lab_and_compliance_tiers",
        )

    hipaa_pct = blocker_pcts.get("no_hipaa_phi_baa", 0.0)
    if hipaa_pct > 0.0 and "enable_hipaa_baa" not in active_shocks:
        _add_item(
            rec_id="enable_hipaa_baa",
            category="compliance",
            title="Add HIPAA / PHI isolation boundary & BAA signing workflow",
            impact_score=min(100.0, hipaa_pct * 1.55 + 4.0),
            affected_pct=hipaa_pct,
            evidence=f"{hipaa_pct}% in clinical, medical-center, and diagnostics segments are blocked by `no_hipaa_phi_baa`.",
            what_to_add=(
                "Provide PHI-isolated workspace mode, automated de-identification checks, and click-through/enterprise BAAs "
                "for medical centers and diagnostics labs."
            ),
            suggested_shock="enable_hipaa_baa",
        )

    # 2. Workflow, bench UX & AI trust improvements
    docx_pct = friction_pcts.get("no_docx_run_export", 0.0)
    mobile_pct = friction_pcts.get("desktop_only_no_offline", 0.0)
    if (docx_pct > 5.0 or mobile_pct > 5.0) and "ship_docx_and_mobile_offline" not in active_shocks:
        peak_pct = max(docx_pct, mobile_pct)
        _add_item(
            rec_id="ship_docx_and_mobile_offline",
            category="core_product_ux",
            title="Add 1-click .docx PI/advisor export + mobile/tablet offline bench capture",
            impact_score=min(100.0, 0.72 * (docx_pct + mobile_pct) + 5.0),
            affected_pct=peak_pct,
            evidence=(
                f"`no_docx_run_export` affects {docx_pct}% (advisor/PI sign-off friction); "
                f"`desktop_only_no_offline` affects {mobile_pct}% (cold room/biosafety hood usage)."
            ),
            what_to_add=(
                "Add clean Markdown/Notebook -> formatted .docx export (embedded Quantify plots + citations) for PIs, "
                "plus a responsive tablet/mobile PWA with offline timer caching and voice/photo bench run capture."
            ),
            suggested_shock="ship_docx_and_mobile_offline",
        )

    justin_pct = max(
        friction_pcts.get("justin_sensitive_data_triggers", 0.0),
        float(metrics.get("justin_trigger_events_pct", 0.0)),
    )
    quantify_pct = friction_pcts.get("quantify_bundle_limits", 0.0)
    if (justin_pct > 5.0 or quantify_pct > 5.0) and "tune_justin_and_quantify" not in active_shocks:
        _add_item(
            rec_id="tune_justin_and_quantify",
            category="ai_and_analytics",
            title="Fix Justin AI false-positive blocks & expand Quantify multi-run bundles",
            impact_score=min(100.0, 0.75 * (justin_pct + quantify_pct) + 4.0),
            affected_pct=max(justin_pct, quantify_pct),
            evidence=(
                f"Justin triggers hit {metrics.get('justin_trigger_events_pct', 0.0)}% of evaluators "
                f"(`justin_sensitive_data_triggers`={friction_pcts.get('justin_sensitive_data_triggers', 0.0)}%); "
                f"`quantify_bundle_limits`={quantify_pct}%."
            ),
            what_to_add=(
                "Replace blunt keyword blocking in Justin AI with transparent local PII/IP redaction previews and zero-retention "
                "guarantees; extend Quantify to link replicate runs across experiments and add GraphPad Prism table/ANOVA parity."
            ),
            suggested_shock="tune_justin_and_quantify",
        )

    # 3. Activation sandbox & PLG retention funnel recommendations
    fr = funnel.get("funnel_rates") or {}
    ret = funnel.get("retention_curve_pct") or {}
    activation_pct = float(fr.get("signup_to_activation_pct", 35.0))
    d7_pct = float(ret.get("d7", 14.0))
    if "no_signup_interactive_sandbox" not in active_shocks and (activation_pct < 55.0 or d7_pct < 20.0):
        gap = max(0.0, 55.0 - activation_pct) + max(0.0, 20.0 - d7_pct)
        _add_item(
            rec_id="add_no_signup_sandbox",
            category="activation_funnel",
            title="Ship <10s no-signup interactive sandbox + pre-populated discipline templates",
            impact_score=min(95.0, 16.0 + 0.85 * gap),
            affected_pct=round(max(0.0, 100.0 - activation_pct), 2),
            evidence=(
                f"Funnel `signup_to_activation`={activation_pct}% | D7 retention={d7_pct}% | "
                f"Wait-and-see={metrics.get('wait_and_see_rate_pct', 0.0)}%."
            ),
            what_to_add=(
                "Let visitors run an interactive assay protocol, plot a live Quantify curve, and download a verified RO-Crate "
                "in <10 seconds before hitting an auth wall to curb empty-state bounce."
            ),
            suggested_shock="no_signup_interactive_sandbox",
        )

    # 4. Pricing, credit wall & switching-inertia recommendations
    cw_hits = float(metrics.get("credit_wall_hits_pct", 0.0))
    cw_up = float(metrics.get("credit_wall_upgrade_rate_pct", 0.0))
    cap_pct = friction_pcts.get("community_100_credit_2gb_cap", 0.0)
    price_pct = friction_pcts.get("pro_18_mo_price_threshold", 0.0)
    if cw_hits >= 12.0 or cap_pct >= 15.0 or price_pct >= 18.0:
        _add_item(
            rec_id="rebalance_credit_wall_and_student_tier",
            category="pricing_and_packaging",
            title="Smooth Community 100-credit cliff & add academic/trainee Pro bridge ($12/mo)",
            impact_score=min(90.0, 0.45 * cw_hits + 0.55 * cap_pct + 0.40 * price_pct),
            affected_pct=max(cw_hits, cap_pct, price_pct),
            evidence=(
                f"{cw_hits}% hit the Community credit/storage cap (upgrade rate {cw_up}%); "
                f"`pro_18_mo_price_threshold`={price_pct}%."
            ),
            what_to_add=(
                "Keep basic protocol logging, manual notes, and RO-Crate exports strictly unmetered; reserve AI credits "
                "for heavy literature synthesis, and test a $12/mo (.edu/student) or $120/yr Pro tier."
            ),
            suggested_shock="pro_price_drop_12" if "pro_price_drop_12" not in active_shocks else None,
        )

    switch_pct = friction_pcts.get("switching_inertia", 0.0)
    mid_lock = float(funnel.get("mid_project_lock_rate_pct", 0.0))
    if switch_pct >= 18.0 or mid_lock >= 35.0:
        _add_item(
            rec_id="reduce_migration_and_mid_project_lock",
            category="onboarding_and_importers",
            title="Add 1-click importers (Benchling/Prism/Zotero/Excel) + 'Start Next Project' waitlist",
            impact_score=min(85.0, 0.55 * switch_pct + 0.25 * mid_lock),
            affected_pct=max(switch_pct, mid_lock),
            evidence=(
                f"`switching_inertia` affects {switch_pct}%; `mid_project_lock_rate`={mid_lock}% "
                f"(shadow bookmarks={fr.get('visitor_to_shadow_bookmark_pct', 0.0)}%)."
            ),
            what_to_add=(
                "Build lossless importers for Prism .pzfx/CSV tables, Benchling exports, Zotero/BibTeX libraries, and messy "
                "Excel sheets; pair with seasonal Summer/new-semester migration reminders for mid-project visitors."
            ),
            suggested_shock=(
                "summer_semester_launch_window" if "summer_semester_launch_window" not in active_shocks else None
            ),
        )

    items.sort(key=lambda x: (-x["impact_score"], x["id"]))

    # Lowest-rated Runline features & weakest/strongest competitive wedges
    feat_ratings = scorecard.get("feature_ratings_1_10") or {}
    weakest_features = [
        {"feature": k, "rating_1_10": v}
        for k, v in sorted(feat_ratings.items(), key=lambda kv: kv[1])[:3]
    ]
    strongest_features = [
        {"feature": k, "rating_1_10": v}
        for k, v in sorted(feat_ratings.items(), key=lambda kv: -kv[1])[:3]
    ]

    vs_stacks = scorecard.get("vs_current_stack_1_10") or {}
    best_wedges = [
        {
            "stack": name,
            "runline_1_10": st["runline_rating_1_10"],
            "incumbent_1_10": st["incumbent_rating_1_10"],
            "net_advantage": st["net_switch_advantage"],
            "cohort_count": st["cohort_count"],
        }
        for name, st in sorted(vs_stacks.items(), key=lambda kv: -kv[1]["net_switch_advantage"])[:3]
    ]
    hardest_matchups = [
        {
            "stack": name,
            "runline_1_10": st["runline_rating_1_10"],
            "incumbent_1_10": st["incumbent_rating_1_10"],
            "net_advantage": st["net_switch_advantage"],
            "cohort_count": st["cohort_count"],
        }
        for name, st in sorted(vs_stacks.items(), key=lambda kv: kv[1]["net_switch_advantage"])[:3]
    ]

    by_sector = segs.get("by_sector") or {}
    best_sector = None
    most_blocked_sector = None
    if by_sector:
        best_sec_name, best_sec_stats = max(
            by_sector.items(), key=lambda kv: float(kv[1].get("signup_intent_rate_pct", 0.0))
        )
        best_sector = {
            "sector": best_sec_name,
            "signup_intent_rate_pct": best_sec_stats["signup_intent_rate_pct"],
            "pro_conversion_intent_pct": best_sec_stats["pro_conversion_intent_pct"],
            "mean_rating_1_10": best_sec_stats.get("mean_rating_1_10"),
        }
        blk_sec_name, blk_sec_stats = max(
            by_sector.items(), key=lambda kv: float(kv[1].get("blocked_or_bounce_rate_pct", 0.0))
        )
        most_blocked_sector = {
            "sector": blk_sec_name,
            "blocked_or_bounce_rate_pct": blk_sec_stats["blocked_or_bounce_rate_pct"],
            "top_objection": blk_sec_stats.get("top_objection"),
        }

    next_shocks: list[str] = []
    for item in items:
        sh = item.get("suggested_shock")
        if sh and sh not in active_shocks and sh not in next_shocks:
            next_shocks.append(sh)

    suggested_schedule = ""
    if next_shocks:
        wave1 = [s for s in next_shocks[:2]]
        wave2 = [s for s in next_shocks[2:4]]
        wave3 = [s for s in next_shocks[4:]]
        parts = [f"1:{','.join(wave1)}"]
        if wave2:
            parts.append(f"3:{','.join(wave2)}")
        if wave3:
            parts.append(f"5:{','.join(wave3)}")
        suggested_schedule = ";".join(parts)

    return {
        "prioritized_actions": items,
        "weakest_feature_pillars": weakest_features,
        "strongest_feature_pillars": strongest_features,
        "strongest_competitive_wedges": best_wedges,
        "hardest_competitive_matchups": hardest_matchups,
        "segment_gtm_focus": {
            "best_converting_sector": best_sector,
            "most_blocked_sector": most_blocked_sector,
        },
        "recommended_next_shocks": next_shocks,
        "suggested_shock_schedule": suggested_schedule,
    }
