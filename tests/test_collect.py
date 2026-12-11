"""Unit tests for Milestone 1 collectors and graceful fallback behavior."""

from __future__ import annotations

import json
import urllib.error
from pathlib import Path

from src.collect import behavioral, demographics, scholarly
from src.collect.pipeline import run_collection


def test_offline_collection_falls_back_cleanly(tmp_path: Path) -> None:
    raw_dir = tmp_path / "raw"
    cache_dir = tmp_path / "cache"
    result = run_collection(live=False, raw_dir=raw_dir, cache_dir=cache_dir)

    assert result["summary"]["demographics_mode"] == "fallback"
    assert result["summary"]["scholarly_mode"] == "fallback"
    assert result["summary"]["behavioral_mode"] == "fallback"
    assert (cache_dir / "resolved_priors.json").exists()

    region_sum = sum(result["demographics"]["region_weights"].values())
    assert abs(region_sum - 1.0) < 1e-4


def test_live_network_failure_triggers_graceful_fallback(monkeypatch, tmp_path: Path) -> None:
    def fail_fetch(*args, **kwargs):
        raise urllib.error.URLError("simulated offline network")

    monkeypatch.setattr(demographics, "fetch_json", fail_fetch)
    monkeypatch.setattr(scholarly, "fetch_json", fail_fetch)
    monkeypatch.setattr(behavioral, "fetch_json", fail_fetch)

    res_demo = demographics.collect_demographics(live=True, raw_dir=tmp_path / "raw")
    res_schol = scholarly.collect_scholarly(live=True, raw_dir=tmp_path / "raw")
    res_behav = behavioral.collect_behavioral(live=True, raw_dir=tmp_path / "raw")

    assert res_demo["collection_meta"]["mode"] == "fallback"
    assert "simulated offline network" in res_demo["collection_meta"]["reason"]
    assert res_schol["collection_meta"]["mode"] == "fallback"
    assert res_behav["collection_meta"]["mode"] == "fallback"


def test_demographics_aggregation_contains_no_pii() -> None:
    seed_data = json.loads(Path("data/seeds/demographics_seed.json").read_text(encoding="utf-8"))
    mock_rows = [
        {
            "row": {
                "state": "MA",
                "education_level": "PhD",
                "age": 31,
                "occupation": "Research Scientist",
                "bachelors_field": "Biology",
                "hobbies_and_interests_list": ["hiking", "cooking"],
                "name": "DoNotStore",
                "uuid": "secret-uuid",
            }
        },
        {
            "row": {
                "state": "CA",
                "education_level": "MS",
                "age": 27,
                "occupation": "Lab Analyst",
                "bachelors_field": "Biochemistry",
                "hobbies_and_interests_list": ["cycling"],
                "email": "x@example.com",
            }
        },
    ] * 6
    agg = demographics._extract_nemotron_aggregates(mock_rows, seed_data)
    serialized = json.dumps(agg)
    assert "DoNotStore" not in serialized
    assert "secret-uuid" not in serialized
    assert "x@example.com" not in serialized
    assert agg["sample_rows_inspected"] == 12
    assert agg["stem_related_rows_in_sample"] == 12


def test_behavioral_multiplatform_aggregation(monkeypatch, tmp_path: Path) -> None:
    def mock_fetch(url: str, **kwargs):
        if "arctic-shift" in url:
            return {"data": [{"title": "Benchling pricing hike vs Excel", "selftext": "GraphPad Prism too expensive", "author": "user123"}]}
        if "stackexchange" in url:
            return {"items": [{"title": "ANOVA plotting in R vs Prism", "tags": ["r", "anova"], "owner": {"display_name": "anon"}}]}
        if "hn.algolia" in url:
            return {"hits": [{"title": "Electronic lab notebook reproducibility & RO-Crate", "author": "hnuser"}]}
        if "forum.posit.co" in url or "help.galaxyproject.org" in url or "discourse.jupyter.org" in url:
            return {"topic_list": {"topics": [{"title": "Exporting ANOVA plots to docx", "tags": ["rstats"]}]}}
        if "mastodon.social" in url:
            return [{"content": "<p>Testing RO-Crate provenance for wet-lab protocols</p>", "account": {"username": "masto_user"}}]
        if "api.github.com" in url:
            return {"items": [{"title": "Add docx export to eLabFTW", "body": "PI demands docx reports"}]}
        raise ValueError(f"Unexpected URL: {url}")

    monkeypatch.setattr(behavioral, "fetch_json", mock_fetch)
    monkeypatch.setattr(behavioral.time, "sleep", lambda *_: None)

    res = behavioral.collect_behavioral(live=True, raw_dir=tmp_path / "raw")
    assert res["collection_meta"]["mode"] == "live"
    counts = res["collection_meta"]["platforms_item_counts"]
    assert counts["reddit"] == 16
    assert counts["stack_exchange"] == 4
    assert counts["hacker_news"] == 4
    assert counts["discourse_forums"] == 3
    assert counts["mastodon"] == 4
    assert counts["github_issues"] == 1

    raw_summary = (tmp_path / "raw" / "community_signals_summary.json").read_text(encoding="utf-8")
    assert "user123" not in raw_summary
    assert "hnuser" not in raw_summary
    assert "masto_user" not in raw_summary
