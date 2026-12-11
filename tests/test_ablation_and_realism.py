"""Ablation, anti-crowd-bias, constraint-gating, action-choice, and ensemble sanity tests."""

from __future__ import annotations

import copy
import json
import random
from pathlib import Path

from src.analyze import analyze_ensemble, analyze_simulation, format_ensemble_markdown
from src.cli import main as cli_main
from src.collect import run_collection
from src.generate import generate_personas, write_personas_jsonl
from src.simulate import resolve_product_state, run_ensemble_simulation, run_simulation
from src.simulate.engine import AgentMemory, compute_belief_inertia, evaluate_persona_against_state


def _make_base_persona() -> dict:
    return {
        "id": "RLP-ABL-001",
        "name": "Test Researcher",
        "age": 29,
        "location_region": "US-Northeast",
        "region_access_status": "allowed_us",
        "education_level": "PhD",
        "career_stage": "postdoc",
        "institution_type": "R1_university",
        "sector": "academic",
        "non_work_context": "commutes by train",
        "discipline": "molecular_cell_biology",
        "primary_workflows": [
            "protocols",
            "bench_timers_execution",
            "notebook_run_capture",
            "quantify_stats_plotting",
            "sign_and_lock_certificates",
        ],
        "runline_feature_interests": {
            "primary_hook_features": [
                "open_verifiable_exports",
                "notebook_run_capture",
                "quantify_stats_and_plotting",
            ],
            "feature_interest_scores": {"open_verifiable_exports": 0.86},
            "feature_driven_appeal": 0.82,
        },
        "current_tools": {
            "eln": "Paper notebook + Word/Google Docs",
            "stats": "GraphPad Prism",
            "refs": "Zotero",
            "competitor_segment": "prism_hybrid",
        },
        "behavioral_gripes": ["graphpad_prism_license_cost", "pi_demands_docx_or_pdf_reports"],
        "competitor_switching_friction": 0.42,
        "personality_ocean": {
            "openness": 0.78,
            "conscientiousness": 0.72,
            "extraversion": 0.52,
            "agreeableness": 0.60,
            "neuroticism": 0.35,
        },
        "risk_tolerance": 0.65,
        "pricing_sensitivity": {
            "preferred_plan": "individual_pro_annual",
            "willingness_to_pay_usd_mo": 28.0,
            "current_estimated_tool_spend_usd_mo": 25,
            "trial_7d_no_card_appeal": 0.72,
            "credit_cap_concern": "low",
            "blocked_by_coming_soon_tiers": [],
        },
        "policy_sensitivities": {
            "geo_block_impact": 0.05,
            "hipaa_phi_blocker": 0.10,
            "soc2_part11_gxp_blocker": 0.15,
            "desktop_no_mobile_offline_friction": 0.42,
            "docx_export_gap_friction": 0.45,
            "quantify_bundle_limit_friction": 0.35,
            "justin_sensitive_trigger_friction": 0.25,
        },
        "standard_setting_posture": {
            "open_format_priority": 0.85,
            "reproducibility_weight": 0.82,
            "cares_about_ro_crate_bagit_certs": True,
            "baseline_adoption_stance": "champion",
        },
        "voice_profile": {"tone": "open_science_advocate", "signature_quote": "Test"},
    }


def test_ablation_region_compliance_and_wtp_change_agent_outcomes() -> None:
    state = resolve_product_state()
    base = _make_base_persona()

    # 1. Region ablation: US allowed vs EU-EEA blocked
    eu_persona = copy.deepcopy(base)
    eu_persona["location_region"] = "EU-EEA-Blocked"
    eu_persona["region_access_status"] = "blocked_eu_eea_uk_ch"
    eu_persona["policy_sensitivities"]["geo_block_impact"] = 1.0

    ev_us = evaluate_persona_against_state(base, state, peer_sentiment=0.5, rng=random.Random(42), apply_inertia=False)
    ev_eu = evaluate_persona_against_state(eu_persona, state, peer_sentiment=0.5, rng=random.Random(42), apply_inertia=False)

    assert ev_us["hard_blockers"] == []
    assert ev_us["signup_intent"] in ("trial_or_pro_intent", "community_free_signup")
    assert "us_only_geo_block" in ev_eu["hard_blockers"]
    assert ev_eu["signup_intent"] == "blocked_bounce"
    assert ev_eu["action"] == "exit"
    assert ev_eu["evaluated_tier"] == "blocked_ineligible"

    # 2. Industry compliance & coming-soon tier ablation
    ind_persona = copy.deepcopy(base)
    ind_persona["sector"] = "industry"
    ind_persona["institution_type"] = "pharma_cro"
    ind_persona["policy_sensitivities"]["soc2_part11_gxp_blocker"] = 0.84
    ind_persona["pricing_sensitivity"]["blocked_by_coming_soon_tiers"] = ["Compliance", "Lab Pro"]

    ev_ind = evaluate_persona_against_state(ind_persona, state, peer_sentiment=0.5, rng=random.Random(42), apply_inertia=False)
    assert "no_soc2_part11_gxp" in ev_ind["hard_blockers"]
    assert "coming_soon_team_tiers_required" in ev_ind["hard_blockers"]
    assert ev_ind["action"] == "exit"

    # 3. Pricing ablation: $8/mo vs $28/mo WTP (tolerable price friction vs Pro conversion)
    low_wtp = copy.deepcopy(base)
    low_wtp["pricing_sensitivity"]["willingness_to_pay_usd_mo"] = 8.0
    low_wtp["pricing_sensitivity"]["credit_cap_concern"] = "high"

    ev_low = evaluate_persona_against_state(low_wtp, state, peer_sentiment=0.5, rng=random.Random(42), apply_inertia=False)
    assert ev_us["pro_conversion_intent"] is True
    assert ev_low["pro_conversion_intent"] is False
    assert "pro_18_mo_price_threshold" in ev_low["tolerable_frictions"]
    assert ev_low["hard_blockers"] == []


def test_ablation_belief_inertia_prevents_instant_crowd_flip() -> None:
    state = resolve_product_state()
    base = _make_base_persona()

    # Hold initial opinion low at 0.38 ("wait_and_see") and feed bullish crowd sentiment (0.90)
    high_inertia_mem = AgentMemory(
        persona_id=base["id"],
        opinion_score=0.38,
        standard_belief=0.60,
        belief_inertia=0.90,
        signup_intent="wait_and_see",
        pro_conversion_intent=False,
        evaluated_tier="status_quo_no_signup",
    )
    low_inertia_mem = AgentMemory(
        persona_id=base["id"],
        opinion_score=0.38,
        standard_belief=0.60,
        belief_inertia=0.25,
        signup_intent="wait_and_see",
        pro_conversion_intent=False,
        evaluated_tier="status_quo_no_signup",
    )

    ev_high = evaluate_persona_against_state(
        base, state, peer_sentiment=0.90, rng=random.Random(1), memory=high_inertia_mem, apply_inertia=True
    )
    ev_low = evaluate_persona_against_state(
        base, state, peer_sentiment=0.90, rng=random.Random(1), memory=low_inertia_mem, apply_inertia=True
    )

    assert ev_high["opinion_score"] < ev_low["opinion_score"]
    assert ev_high["signup_intent"] == "wait_and_see"
    assert ev_high["status_quo_retained"] is True
    assert compute_belief_inertia(base) >= 0.42


def test_actions_lurk_read_post_exit_and_multiseed_ensemble(tmp_path: Path, capsys) -> None:
    priors = run_collection(live=False, raw_dir=tmp_path / "raw", cache_dir=tmp_path / "cache")
    personas = generate_personas(count=1000, seed=42, priors=priors)

    sim = run_simulation(personas, rounds=4, sample_size=80, anchor_count=12, seed=42)
    analysis = analyze_simulation(sim)
    actions = set(analysis["round_action_distribution"].keys())
    assert {"lurk", "read", "post", "exit"}.issubset(actions)
    assert analysis["metrics"]["opinion_polarization_std"] > 0.0
    assert analysis["metrics"]["status_quo_retention_rate_pct"] > 50.0

    # Verify multi-seed ensemble spread & disagreement metrics + CLI wiring
    ens = run_ensemble_simulation(personas, seeds=[42, 101, 202], rounds=3, sample_size=60, anchor_count=10)
    ens_analysis = analyze_ensemble(ens)
    assert ens_analysis["run_count"] == 3
    assert "signup_intent_rate_pct" in ens_analysis["metric_distributions"]
    assert ens_analysis["metric_distributions"]["signup_intent_rate_pct"]["spread"] >= 0.0
    md = format_ensemble_markdown(ens_analysis)
    assert "Multi-Seed Ensemble Report" in md

    personas_path = write_personas_jsonl(personas, tmp_path / "personas.jsonl")
    out_path = tmp_path / "ensemble.json"
    assert (
        cli_main(
            [
                "simulate",
                "--input",
                str(personas_path),
                "--rounds",
                "3",
                "--sample-size",
                "50",
                "--anchors",
                "8",
                "--seeds",
                "42,101",
                "--output",
                str(out_path),
            ]
        )
        == 0
    )
    assert "Multi-Seed Ensemble Report" in capsys.readouterr().out
    saved = json.loads(out_path.read_text(encoding="utf-8"))
    assert saved["ensemble_analysis"]["run_count"] == 2


def test_market_launch_funnel_realistic_cold_start_and_shock_response(tmp_path: Path) -> None:
    priors = run_collection(live=False, raw_dir=tmp_path / "raw", cache_dir=tmp_path / "cache")
    personas = generate_personas(count=1000, seed=42, priors=priors)

    base = run_simulation(
        personas,
        rounds=4,
        sample_size=60,
        anchor_count=10,
        seed=42,
        market_profile="realistic_day1_launch",
    )
    funnel = base["market_launch_funnel"]
    rates = funnel["funnel_rates"]
    tam = funnel["addressable_market_penetration_pct"]

    assert funnel["starting_unaided_awareness_pct"] < 1.0
    assert 1.0 <= rates["visitor_to_free_or_trial_signup_pct"] <= 15.0
    assert 1.5 <= rates["signup_to_paid_pro_pct"] <= 18.0
    assert tam["paying_individual_pro_pct"] < 1.0
    ret = funnel["retention_curve_pct"]
    assert ret["d1"] > ret["d7"] > ret["d30"] > 0.0
    assert funnel["mid_project_lock_rate_pct"] > 50.0
    assert "show_hn_and_tech_social" in funnel["real_world_reactions"]

    shocked = run_simulation(
        personas,
        rounds=4,
        sample_size=60,
        anchor_count=10,
        seed=42,
        shocks=[
            "launch_lab_and_compliance_tiers",
            "ship_docx_and_mobile_offline",
            "no_signup_interactive_sandbox",
            "summer_semester_launch_window",
        ],
        shock_round=2,
        market_profile="realistic_day1_launch",
    )
    s_funnel = shocked["market_launch_funnel"]
    assert s_funnel["effective_viral_k_factor"] > funnel["effective_viral_k_factor"]
    assert s_funnel["funnel_rates"]["signup_to_activation_pct"] > rates["signup_to_activation_pct"]
    assert s_funnel["funnel_rates"]["visitor_to_free_or_trial_signup_pct"] > rates["visitor_to_free_or_trial_signup_pct"]
    assert s_funnel["retention_curve_pct"]["d30"] > ret["d30"]
    assert s_funnel["addressable_market_penetration_pct"]["paying_individual_pro_pct"] > tam["paying_individual_pro_pct"]


def test_lab_clusters_segment_matrix_credit_wall_and_shock_schedule(tmp_path: Path, capsys) -> None:
    priors = run_collection(live=False, raw_dir=tmp_path / "raw", cache_dir=tmp_path / "cache")
    personas = generate_personas(count=1500, seed=42, priors=priors)

    # Historical analog check: Academic US roles have higher baseline signup intent than regulated industry
    baseline = run_simulation(personas, rounds=5, sample_size=120, anchor_count=12, seed=42)
    base_an = analyze_simulation(baseline)

    assert baseline["config"]["lab_clusters"] >= 50
    assert baseline["config"]["independent_agents"] > 200
    segs = base_an["segment_breakdowns"]
    assert "independent_solo" in segs["by_adoption_topology"]
    assert "lab_or_team_cluster" in segs["by_adoption_topology"]
    assert segs["by_sector"]["academic"]["signup_intent_rate_pct"] > segs["by_sector"]["industry"]["signup_intent_rate_pct"]

    matrix = segs["by_career_stage_x_discipline"]
    for stage in ("pi_faculty", "postdoc", "phd_student", "lab_tech_manager", "undergrad", "statistician_data_analyst"):
        assert stage in matrix
        assert len(matrix[stage]) >= 2

    # Credit wall & Justin trigger tracking should be active across 5 rounds
    assert base_an["metrics"]["credit_wall_hits_pct"] >= 0.0
    assert base_an["metrics"]["justin_trigger_events_pct"] > 0.0

    # Staged multi-wave roadmap via CLI --shock-schedule
    personas_path = write_personas_jsonl(personas, tmp_path / "personas.jsonl")
    out_path = tmp_path / "roadmap_run.json"
    assert (
        cli_main(
            [
                "simulate",
                "--input",
                str(personas_path),
                "--rounds",
                "6",
                "--sample-size",
                "100",
                "--anchors",
                "12",
                "--season",
                "fall_chaos",
                "--shock-schedule",
                "1:no_signup_interactive_sandbox;3:ship_docx_and_mobile_offline,tune_justin_and_quantify;5:lift_geo_block,launch_lab_and_compliance_tiers",
                "--output",
                str(out_path),
            ]
        )
        == 0
    )
    stdout = capsys.readouterr().out
    assert "Role x Field Distribution Highlights" in stdout
    saved = json.loads(out_path.read_text(encoding="utf-8"))
    round_shocks = {r["round"]: r["shocks_applied"] for r in saved["simulation"]["round_logs"]}
    assert round_shocks[1] == ["no_signup_interactive_sandbox"]
    assert round_shocks[3] == ["ship_docx_and_mobile_offline", "tune_justin_and_quantify"]
    assert round_shocks[5] == ["lift_geo_block", "launch_lab_and_compliance_tiers"]
    assert saved["analysis"]["metrics"]["signup_intent_rate_pct"] > base_an["metrics"]["signup_intent_rate_pct"]


def test_oasis_social_feed_threads_upvotes_and_live_llm_dialogue(monkeypatch, tmp_path: Path) -> None:
    from src.simulate import social_feed

    priors = run_collection(live=False, raw_dir=tmp_path / "raw", cache_dir=tmp_path / "cache")
    personas = generate_personas(count=1000, seed=42, priors=priors)

    # 1. Offline / deterministic OASIS social feed (posts, replies, upvotes, follow graph)
    sim_det = run_simulation(personas, rounds=4, sample_size=80, anchor_count=12, seed=42)
    feed_det = sim_det["social_feed_summary"]
    assert feed_det["total_posts"] >= 10
    assert feed_det["total_replies"] >= 3
    assert feed_det["total_upvotes"] >= 5
    assert feed_det["llm_generated_turns"] == 0
    assert len(feed_det["top_debated_threads"]) >= 1

    # 2. Live LLM multi-turn post + reply generation (mocked OpenAI-compatible endpoint)
    calls = {"n": 0}

    def mock_llm(prompt: str) -> str:
        calls["n"] += 1
        if "Reply directly" in prompt:
            return f"LLM Reply #{calls['n']}: Valid concern on .docx/compliance, though RO-Crate exports help."
        return f"LLM Post #{calls['n']}: Testing Runline Quantify + protocols against our current stack."

    monkeypatch.setattr(social_feed, "_call_openai_compatible_llm", mock_llm)
    sim_llm = run_simulation(
        personas,
        rounds=3,
        sample_size=60,
        anchor_count=10,
        seed=42,
        enable_llm_dialogue=True,
        max_llm_turns_per_round=6,
    )
    feed_llm = sim_llm["social_feed_summary"]
    assert 1 <= feed_llm["llm_generated_turns"] <= 18
    assert calls["n"] == feed_llm["llm_generated_turns"]
    an_llm = analyze_simulation(sim_llm)
    assert "social_feed_summary" in an_llm


def test_runline_1_to_10_scorecard_bounds_and_shock_progression(tmp_path: Path) -> None:
    priors = run_collection(live=False, raw_dir=tmp_path / "raw", cache_dir=tmp_path / "cache")
    personas = generate_personas(count=1000, seed=42, priors=priors)

    base = run_simulation(personas, rounds=4, sample_size=60, anchor_count=10, seed=42)
    base_an = analyze_simulation(base)
    sc_base = base_an["runline_scorecard_1_10"]

    assert 1.0 <= sc_base["overall_mean_1_10"] <= 10.0
    for val in sc_base["dimension_ratings_1_10"].values():
        assert 1.0 <= val <= 10.0
    for val in sc_base["feature_ratings_1_10"].values():
        assert 1.0 <= val <= 10.0
    assert sc_base["sector_ratings_1_10"]["academic"] > sc_base["sector_ratings_1_10"]["industry"]
    assert "Paper + Excel/Word/Google (No Lab Software)" in sc_base["vs_current_stack_1_10"]

    shocked = run_simulation(
        personas,
        rounds=4,
        sample_size=60,
        anchor_count=10,
        seed=42,
        shocks=[
            "lift_geo_block",
            "launch_lab_and_compliance_tiers",
            "ship_docx_and_mobile_offline",
            "tune_justin_and_quantify",
        ],
        shock_round=2,
    )
    sc_shocked = analyze_simulation(shocked)["runline_scorecard_1_10"]
    assert sc_shocked["overall_mean_1_10"] > sc_base["overall_mean_1_10"]
    assert sc_shocked["feature_ratings_1_10"]["bench_timers_execution"] > sc_base["feature_ratings_1_10"]["bench_timers_execution"]
    assert sc_shocked["feature_ratings_1_10"]["justin_ai"] > sc_base["feature_ratings_1_10"]["justin_ai"]
    assert sc_shocked["dimension_ratings_1_10"]["compliance_and_access_readiness"] > sc_base["dimension_ratings_1_10"]["compliance_and_access_readiness"]
