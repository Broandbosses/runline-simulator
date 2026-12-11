"""Unit and schema-validation tests for Milestone 2 persona generation."""

from __future__ import annotations

from pathlib import Path

from src.collect import run_collection
from src.config import REQUIRED_PERSONA_FIELDS
from src.generate import generate_personas, load_personas_jsonl, write_personas_jsonl


def test_deterministic_1200_persona_schema_and_uniqueness(tmp_path: Path) -> None:
    priors = run_collection(live=False, raw_dir=tmp_path / "raw", cache_dir=tmp_path / "cache")
    personas_a = generate_personas(count=1200, seed=42, priors=priors)
    personas_b = generate_personas(count=1200, seed=42, priors=priors)
    personas_c = generate_personas(count=1200, seed=99, priors=priors)

    assert len(personas_a) == 1200
    assert personas_a == personas_b
    assert personas_a != personas_c

    out_file = write_personas_jsonl(personas_a, tmp_path / "personas.jsonl")
    reloaded = load_personas_jsonl(out_file)
    assert len(reloaded) == 1200

    segments = {p["current_tools"].get("competitor_segment") for p in reloaded}
    assert "no_specialized_software" in segments
    assert "office_suite_only" in segments
    assert "google_workspace_only" in segments
    assert "statistical_workbench" in segments
    assert "academic_eln_competitor" in segments
    assert "ai_literature_stack" in segments
    assert "pharma_signals_competitor" in segments

    institutions = {p["institution_type"] for p in reloaded}
    assert len(institutions) >= 11
    stages = {p["career_stage"] for p in reloaded}
    assert "statistician_data_analyst" in stages
    assert len(reloaded[0]["runline_feature_interests"]["primary_hook_features"]) == 3

    academic = [p for p in reloaded if p["sector"] == "academic"]
    industry = [p for p in reloaded if p["sector"] == "industry"]
    assert academic and industry
    mean_acad_wtp = sum(p["pricing_sensitivity"]["willingness_to_pay_usd_mo"] for p in academic) / len(academic)
    mean_ind_wtp = sum(p["pricing_sensitivity"]["willingness_to_pay_usd_mo"] for p in industry) / len(industry)
    mean_acad_soc2 = sum(p["policy_sensitivities"]["soc2_part11_gxp_blocker"] for p in academic) / len(academic)
    mean_ind_soc2 = sum(p["policy_sensitivities"]["soc2_part11_gxp_blocker"] for p in industry) / len(industry)
    mean_acad_docx = sum(p["policy_sensitivities"]["docx_export_gap_friction"] for p in academic) / len(academic)
    mean_ind_docx = sum(p["policy_sensitivities"]["docx_export_gap_friction"] for p in industry) / len(industry)

    assert mean_ind_wtp > mean_acad_wtp + 10.0
    assert mean_ind_soc2 > mean_acad_soc2 + 0.35
    assert mean_acad_docx > mean_ind_docx + 0.25

    seen_ids: set[str] = set()
    for p in reloaded:
        for field in REQUIRED_PERSONA_FIELDS:
            assert field in p, f"Missing required field: {field}"
            assert p[field] is not None
        assert p["id"] not in seen_ids
        seen_ids.add(p["id"])
        assert 18 <= p["age"] <= 85
        assert len(p["primary_workflows"]) >= 1
        assert len(p["behavioral_gripes"]) >= 2
        for trait, val in p["personality_ocean"].items():
            assert 0.05 <= val <= 0.98, f"OCEAN {trait} out of bounds: {val}"
        assert p["region_access_status"] in (
            "allowed_us",
            "blocked_eu_eea_uk_ch",
            "unsupported_non_us_international",
        )
