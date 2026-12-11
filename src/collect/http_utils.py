"""Shared HTTP JSON and seed-loading utilities for Milestone 1 collectors."""

from __future__ import annotations

import json
import logging
import urllib.request
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

DEFAULT_USER_AGENT = "runline-simulator/0.1 (research persona simulator; public open-science)"


def fetch_json(
    url: str,
    *,
    timeout: float = 12.0,
    headers: dict[str, str] | None = None,
) -> Any:
    """Fetch JSON from a public HTTP GET endpoint with explicit timeout and User-Agent."""
    req_headers = {
        "User-Agent": DEFAULT_USER_AGENT,
        "Accept": "application/json",
    }
    if headers:
        req_headers.update(headers)
    req = urllib.request.Request(url, headers=req_headers, method="GET")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read().decode("utf-8")
    return json.loads(raw)


def post_json(
    url: str,
    body: dict[str, Any],
    *,
    timeout: float = 12.0,
    headers: dict[str, str] | None = None,
) -> Any:
    """POST JSON to a public HTTP endpoint (e.g., NIH RePORTER API) and parse JSON response."""
    req_headers = {
        "User-Agent": DEFAULT_USER_AGENT,
        "Accept": "application/json",
        "Content-Type": "application/json",
    }
    if headers:
        req_headers.update(headers)
    data = json.dumps(body).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers=req_headers, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read().decode("utf-8")
    return json.loads(raw)


def load_json_file(path: Path) -> dict[str, Any]:
    """Load a UTF-8 JSON file from disk."""
    with path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def write_json_file(path: Path, payload: dict[str, Any]) -> None:
    """Write a JSON payload safely, creating parent directories as needed."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=2, sort_keys=False)
        fh.write("\n")


def normalize_weights(weights: dict[str, float]) -> dict[str, float]:
    """Normalize positive numeric weights so they sum to 1.0."""
    positive = {k: max(0.0, float(v)) for k, v in weights.items()}
    total = sum(positive.values())
    if total <= 0:
        n = max(len(positive), 1)
        return {k: 1.0 / n for k in positive}
    return {k: round(v / total, 6) for k, v in positive.items()}
