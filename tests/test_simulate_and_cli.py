"""Unit tests for Milestone 3 simulation engine, interventions, analyzer, and CLI."""

from __future__ import annotations

import json
from pathlib import Path

from src.analyze import analyze_simulation, format_report_markdown, summarize_cohort
from src.cli import main as cli_main
from src.collect import run_collection
from src.generate import generate_personas, write_personas_jsonl
from src.simulate import run_simulation


def test_simulation_shocks_reduce_blockers_and_raise_signup(tmp_path: Path) -> None:
    priors = run_collection(live=False, raw_dir=tmp_path / "raw", cache_dir=tmp_path / "cache")
    personas = generate_personas(count=1000, seed=42, priors=priors)

    baseline = run_simulation(personas, rounds=4, sample_size=60, anchor_count=10, seed=42)
    base_analysis = analyze_simulation(baseline)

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
        ],
        shock_round=2,
    )
    shock_analysis = analyze_simulation(shocked)

    assert len(baseline["anchor_memories"]) == 10
    for mem in baseline["anchor_memories"]:
        assert len(mem["recent_reactions"]) <= 3

    assert (
        shock_analysis["metrics"]["blocked_or_bounce_rate_pct"]
        < base_analysis["metrics"]["blocked_or_bounce_rate_pct"]
    )
    assert (
        shock_analysis["metrics"]["signup_intent_rate_pct"]
        > base_analysis["metrics"]["signup_intent_rate_pct"]
    )

    md = format_report_markdown(shock_analysis)
    assert "# Runline Simulator Evaluation Report" in md
    assert "lift_geo_block" in md
    assert "## Product Recommendations & What to Add Next" in md

    base_recs = base_analysis["recommendations"]
    shock_recs = shock_analysis["recommendations"]
    assert len(base_recs["prioritized_actions"]) >= 4
    scores = [item["impact_score"] for item in base_recs["prioritized_actions"]]
    assert scores == sorted(scores, reverse=True)
    base_shocks = set(base_recs["recommended_next_shocks"])
    assert "lift_geo_block" in base_shocks
    assert "lift_geo_block" not in set(shock_recs["recommended_next_shocks"])
    assert "launch_lab_and_compliance_tiers" not in set(shock_recs["recommended_next_shocks"])
    assert "ship_docx_and_mobile_offline" not in set(shock_recs["recommended_next_shocks"])
    assert len(base_recs["weakest_feature_pillars"]) == 3
    assert len(base_recs["strongest_competitive_wedges"]) == 3
    assert base_recs["segment_gtm_focus"]["best_converting_sector"] is not None


def test_cli_end_to_end(tmp_path: Path, capsys) -> None:
    priors = run_collection(live=False, raw_dir=tmp_path / "raw", cache_dir=tmp_path / "cache")
    personas = generate_personas(count=1050, seed=7, priors=priors)
    personas_path = write_personas_jsonl(personas, tmp_path / "personas.jsonl")
    run_path = tmp_path / "run.json"

    assert cli_main(["cohort", "--input", str(personas_path)]) == 0
    cohort_out = json.loads(capsys.readouterr().out)
    assert cohort_out["total_personas"] == 1050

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
                "--output",
                str(run_path),
            ]
        )
        == 0
    )
    sim_stdout = capsys.readouterr().out
    assert "Conversion, Inertia & Polarization Metrics" in sim_stdout
    assert run_path.exists()

    assert cli_main(["report", "--run", str(run_path), "--format", "json"]) == 0
    report_json = json.loads(capsys.readouterr().out)
    assert report_json["cohort_size"] == 1050
    assert "prioritized_actions" in report_json["recommendations"]
    assert "Suggested Next Counterfactual Schedule" in sim_stdout
    summary = summarize_cohort(personas)
    assert summary["total_personas"] == 1050


def test_mirofish_seed_report_ingestion_drives_reactions_and_negation_safety(tmp_path: Path, capsys) -> None:
    priors = run_collection(live=False, raw_dir=tmp_path / "raw", cache_dir=tmp_path / "cache")
    personas = generate_personas(count=1000, seed=99, priors=priors)
    personas_path = write_personas_jsonl(personas, tmp_path / "personas.jsonl")

    # Baseline disclaimer brief: mentions blocked/not supported terms negatively -> must NOT unlock shocks.
    baseline_brief = (
        "# Runline v1 Public Summary\n"
        "Runline offers RO-Crate exports and Quantify plotting at $18/mo. "
        "EU access is not supported yet, no HIPAA or SOC 2 yet, and .docx export is unavailable."
    )
    base_res = run_simulation(
        personas,
        rounds=3,
        sample_size=50,
        anchor_count=8,
        seed=99,
        seed_report=baseline_brief,
    )
    assert base_res["seed_brief"]["inferred_shocks"] == []

    # Release report brief: announces EU launch, .docx/mobile offline, and no-signup interactive sandbox.
    release_brief = (
        "# Runline Q2 Release Announcement\n"
        "We launched EU and UK regional support with GDPR compliance, shipped .docx export plus mobile app offline capture, "
        "and added a no-signup interactive sandbox for Quantify and RO-Crate previews."
    )
    brief_file = tmp_path / "release_report.md"
    brief_file.write_text(release_brief, encoding="utf-8")
    out_path = tmp_path / "brief_run.json"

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
                "--seed",
                "99",
                "--report-file",
                str(brief_file),
                "--output",
                str(out_path),
            ]
        )
        == 0
    )
    stdout_md = capsys.readouterr().out
    assert "Runline Q2 Release Announcement" in stdout_md
    assert "Product Recommendations & What to Add Next" in stdout_md

    saved = json.loads(out_path.read_text(encoding="utf-8"))
    brief_meta = saved["analysis"]["seed_brief"]
    assert brief_meta["provided"] is True
    assert "lift_geo_block" in brief_meta["inferred_shocks"]
    assert "ship_docx_and_mobile_offline" in brief_meta["inferred_shocks"]
    assert "no_signup_interactive_sandbox" in brief_meta["inferred_shocks"]

    base_analysis = analyze_simulation(base_res)
    assert (
        saved["analysis"]["metrics"]["blocked_or_bounce_rate_pct"]
        < base_analysis["metrics"]["blocked_or_bounce_rate_pct"]
    )
    threads = saved["simulation"]["social_feed_summary"]["top_debated_threads"]
    assert threads
    assert "Runline Q2 Release Announcement" in threads[0]["content"]
