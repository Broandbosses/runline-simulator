"""Milestone 2: Deterministic combinatorial persona sampling & optional anchor enrichment."""

from .enrich import enrich_anchor_personas
from .sampler import (
    generate_personas,
    iter_personas,
    iter_personas_jsonl,
    load_personas_jsonl,
    stream_personas_jsonl,
    write_personas_jsonl,
)

__all__ = [
    "enrich_anchor_personas",
    "generate_personas",
    "iter_personas",
    "iter_personas_jsonl",
    "load_personas_jsonl",
    "stream_personas_jsonl",
    "write_personas_jsonl",
]
