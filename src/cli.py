"""Command-line interface for runline-simulator."""

from __future__ import annotations

import argparse
import json
import logging
import random
from pathlib import Path
from typing import Any

from src.analyze import (
    analyze_ensemble,
    analyze_simulation,
    format_ensemble_markdown,
    format_report_markdown,
    summarize_cohort,
)
from src.collect import run_collection
from src.config import DEFAULT_PERSONA_COUNT, DEFAULT_SEED, PERSONAS_DIR, RUNS_DIR
from src.generate import (
    enrich_anchor_personas,
    generate_personas,
    iter_personas_jsonl,
    stream_personas_jsonl,
    write_personas_jsonl,
)
from src.simulate import (
    AVAILABLE_SHOCKS,
    DEFAULT_MARKET_PROFILE,
    DEFAULT_SEASON,
    run_ensemble_simulation,
    run_simulation,
)


def _parse_shocks(raw: str) -> list[str]:
    if not raw.strip():
        return []
    return [part.strip() for part in raw.split(",") if part.strip()]


def _parse_shock_schedule(raw: str) -> dict[int, list[str]] | None:
    """Parse staged roadmap schedule like '1:no_signup_interactive_sandbox;3:ship_docx_and_mobile_offline'."""
    if not raw.strip():
        return None
    schedule: dict[int, list[str]] = {}
    for segment in raw.split(";"):
        seg = segment.strip()
        if not seg or ":" not in seg:
            continue
        r_str, names_str = seg.split(":", 1)
        round_idx = int(r_str.strip())
        names = [n.strip() for n in names_str.split(",") if n.strip()]
        if names:
            schedule.setdefault(round_idx, []).extend(names)
    return schedule or None


def _parse_seeds(raw: str, base_seed: int, ensemble_count: int) -> list[int]:
    if raw.strip():
        return [int(part.strip()) for part in raw.split(",") if part.strip()]
    if ensemble_count > 1:
        return [base_seed + idx * 101 for idx in range(ensemble_count)]
    return [base_seed]


def _load_eval_pool(input_path: Path, eval_pool_size: int | None, seed: int) -> list[dict[str, Any]]:
    """Stream JSONL into a bounded reservoir pool when cohort is huge (e.g. 500k)."""
    if eval_pool_size is None or eval_pool_size <= 0:
        return list(iter_personas_jsonl(input_path))

    rng = random.Random(seed)
    reservoir: list[dict[str, Any]] = []
    for idx, persona in enumerate(iter_personas_jsonl(input_path)):
        if idx < eval_pool_size:
            reservoir.append(persona)
        else:
            j = rng.randint(0, idx)
            if j < eval_pool_size:
                reservoir[j] = persona
    return reservoir


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="runline-sim",
        description="Reproducible persona generation and MiroFish/OASIS-inspired evaluation simulator for Runline.",
    )
    parser.add_argument("-v", "--verbose", action="store_true", help="Enable verbose logging")
    sub = parser.add_subparsers(dest="command", required=True)

    p_collect = sub.add_parser("collect", help="Collect demographic, scholarly, and behavioral priors")
    p_collect.add_argument("--offline", action="store_true", help="Skip live HTTP requests and use curated seeds")

    p_gen = sub.add_parser("generate", help="Deterministically generate personas to JSONL")
    p_gen.add_argument("--count", type=int, default=DEFAULT_PERSONA_COUNT, help="Number of personas to generate")
    p_gen.add_argument("--seed", type=int, default=DEFAULT_SEED, help="Random seed for reproducibility")
    p_gen.add_argument(
        "--output",
        type=Path,
        default=PERSONAS_DIR / "personas.jsonl",
        help="Output JSONL path",
    )
    p_gen.add_argument(
        "--enrich-anchors",
        type=int,
        default=0,
        help="Optional number of spotlight anchors to enrich via SIM_LLM_BASE_URL (default: 0)",
    )

    p_cohort = sub.add_parser("cohort", help="Inspect cohort distributions from generated personas.jsonl")
    p_cohort.add_argument(
        "--input",
        type=Path,
        default=PERSONAS_DIR / "personas.jsonl",
        help="Input personas JSONL path",
    )

    p_sim = sub.add_parser("simulate", help="Run stratified multi-round or multi-seed ensemble simulation")
    p_sim.add_argument("--input", type=Path, default=PERSONAS_DIR / "personas.jsonl")
    p_sim.add_argument("--rounds", type=int, default=4)
    p_sim.add_argument("--sample-size", type=int, default=80)
    p_sim.add_argument("--anchors", type=int, default=12)
    p_sim.add_argument("--seed", type=int, default=DEFAULT_SEED)
    p_sim.add_argument(
        "--seeds",
        type=str,
        default="",
        help="Optional comma-separated seeds for multi-seed ensemble (e.g. 42,101,202,303,404)",
    )
    p_sim.add_argument(
        "--ensemble-count",
        type=int,
        default=1,
        help="Number of ensemble seeds to run if --seeds is omitted (default: 1)",
    )
    p_sim.add_argument(
        "--eval-pool-size",
        type=int,
        default=15000,
        help="Maximum stratified reservoir pool size loaded from large JSONL files (default: 15000)",
    )
    p_sim.add_argument(
        "--market-profile",
        type=str,
        default=DEFAULT_MARKET_PROFILE,
        choices=["realistic_day1_launch", "steady_organic_plg"],
        help="Real-world launch traction & PLG funnel profile",
    )
    p_sim.add_argument(
        "--season",
        type=str,
        default=DEFAULT_SEASON,
        choices=["fall_chaos", "spring_pilot", "summer_golive"],
        help="Academic/lab calendar seasonality window",
    )
    p_sim.add_argument(
        "--shocks",
        type=str,
        default="",
        help=f"Comma-separated shocks ({', '.join(sorted(AVAILABLE_SHOCKS))})",
    )
    p_sim.add_argument("--shock-round", type=int, default=2)
    p_sim.add_argument(
        "--shock-schedule",
        type=str,
        default="",
        help="Optional multi-wave roadmap schedule (e.g. '1:no_signup_interactive_sandbox;3:ship_docx_and_mobile_offline')",
    )
    p_sim.add_argument(
        "--llm-dialogue",
        action="store_true",
        help="Enable live multi-turn LLM posts & replies via SIM_LLM_BASE_URL/SIM_LLM_MODEL",
    )
    p_sim.add_argument(
        "--max-llm-turns",
        type=int,
        default=8,
        help="Max live LLM posts/replies per round when --llm-dialogue is enabled (default: 8)",
    )
    p_sim.add_argument(
        "--report-file",
        type=Path,
        default=None,
        help="Optional MiroFish-style seed content/report file (.md/.txt) for the swarm to read and react to",
    )
    p_sim.add_argument(
        "--report-text",
        type=str,
        default="",
        help="Optional inline seed content/report string for the swarm to evaluate",
    )
    p_sim.add_argument("--output", type=Path, default=RUNS_DIR / "latest_run.json")

    p_rep = sub.add_parser("report", help="Print a Markdown or JSON report for a saved simulation or ensemble run")
    p_rep.add_argument("--run", type=Path, default=RUNS_DIR / "latest_run.json")
    p_rep.add_argument("--format", choices=["markdown", "json"], default="markdown")

    p_all = sub.add_parser("run-all", help="Run collect -> generate -> simulate -> report end-to-end")
    p_all.add_argument("--offline", action="store_true", help="Skip live HTTP calls")
    p_all.add_argument("--count", type=int, default=DEFAULT_PERSONA_COUNT)
    p_all.add_argument("--seed", type=int, default=DEFAULT_SEED)
    p_all.add_argument("--rounds", type=int, default=4)
    p_all.add_argument("--sample-size", type=int, default=80)
    p_all.add_argument("--anchors", type=int, default=12)
    p_all.add_argument("--shocks", type=str, default="")
    p_all.add_argument("--shock-round", type=int, default=2)

    return parser


def _write_run_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=2)
        fh.write("\n")


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    logging.basicConfig(
        level=logging.INFO if args.verbose else logging.WARNING,
        format="%(levelname)s %(name)s: %(message)s",
    )

    if args.command == "collect":
        resolved = run_collection(live=not args.offline)
        print(json.dumps(resolved["summary"], indent=2))
        return 0

    if args.command == "generate":
        if args.enrich_anchors > 0:
            personas = generate_personas(count=args.count, seed=args.seed)
            personas, enrich_meta = enrich_anchor_personas(personas, max_anchors=args.enrich_anchors)
            out_path = write_personas_jsonl(personas, args.output)
        else:
            enrich_meta = {"enabled": False, "enriched_count": 0}
            out_path = stream_personas_jsonl(
                count=args.count,
                seed=args.seed,
                output_path=args.output,
            )
        print(
            json.dumps(
                {
                    "generated": args.count,
                    "seed": args.seed,
                    "output": str(out_path.as_posix()),
                    "enrichment": enrich_meta,
                },
                indent=2,
            )
        )
        return 0

    if args.command == "cohort":
        print(json.dumps(summarize_cohort(iter_personas_jsonl(args.input)), indent=2))
        return 0

    if args.command == "simulate":
        seeds = _parse_seeds(args.seeds, args.seed, args.ensemble_count)
        personas = _load_eval_pool(args.input, args.eval_pool_size, seeds[0])
        shocks = _parse_shocks(args.shocks)
        shock_schedule = _parse_shock_schedule(args.shock_schedule)
        seed_report = args.report_text or (
            args.report_file.read_text(encoding="utf-8") if args.report_file else None
        )

        if len(seeds) > 1:
            ens_result = run_ensemble_simulation(
                personas,
                seeds=seeds,
                rounds=args.rounds,
                sample_size=args.sample_size,
                anchor_count=args.anchors,
                shocks=shocks,
                shock_round=args.shock_round,
                shock_schedule=shock_schedule,
                eval_pool_size=args.eval_pool_size,
                market_profile=args.market_profile,
                season=args.season,
                enable_llm_dialogue=args.llm_dialogue,
                max_llm_turns_per_round=args.max_llm_turns,
                seed_report=seed_report,
            )
            ens_analysis = analyze_ensemble(ens_result)
            _write_run_json(args.output, {"ensemble": ens_result, "ensemble_analysis": ens_analysis})
            print(format_ensemble_markdown(ens_analysis))
            return 0

        sim_result = run_simulation(
            personas,
            rounds=args.rounds,
            sample_size=args.sample_size,
            anchor_count=args.anchors,
            seed=seeds[0],
            shocks=shocks,
            shock_round=args.shock_round,
            shock_schedule=shock_schedule,
            eval_pool_size=args.eval_pool_size,
            market_profile=args.market_profile,
            season=args.season,
            enable_llm_dialogue=args.llm_dialogue,
            max_llm_turns_per_round=args.max_llm_turns,
            seed_report=seed_report,
        )
        analysis = analyze_simulation(sim_result)
        _write_run_json(args.output, {"simulation": sim_result, "analysis": analysis})
        print(format_report_markdown(analysis))
        return 0

    if args.command == "report":
        with args.run.open("r", encoding="utf-8") as fh:
            saved = json.load(fh)
        if "ensemble_analysis" in saved or "ensemble" in saved:
            ens_analysis = saved.get("ensemble_analysis") or analyze_ensemble(saved["ensemble"])
            if args.format == "json":
                print(json.dumps(ens_analysis, indent=2))
            else:
                print(format_ensemble_markdown(ens_analysis))
            return 0

        analysis = saved.get("analysis") or analyze_simulation(saved["simulation"])
        if args.format == "json":
            print(json.dumps(analysis, indent=2))
        else:
            print(format_report_markdown(analysis))
        return 0

    if args.command == "run-all":
        resolved = run_collection(live=not args.offline)
        personas = generate_personas(count=args.count, seed=args.seed, priors=resolved)
        personas_path = write_personas_jsonl(personas, PERSONAS_DIR / "personas.jsonl")
        sim_result = run_simulation(
            personas,
            rounds=args.rounds,
            sample_size=args.sample_size,
            anchor_count=args.anchors,
            seed=args.seed,
            shocks=_parse_shocks(args.shocks),
            shock_round=args.shock_round,
        )
        analysis = analyze_simulation(sim_result)
        _write_run_json(
            RUNS_DIR / "latest_run.json",
            {"collection_summary": resolved["summary"], "simulation": sim_result, "analysis": analysis},
        )
        print("Collection Summary:", json.dumps(resolved["summary"]))
        print(f"Personas Written: {len(personas)} -> {personas_path.as_posix()}\n")
        print(format_report_markdown(analysis))
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
