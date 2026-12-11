"""Optional low-cost/local LLM enrichment toggle for spotlight anchor personas.

Uses strictly user-configured environment variables (SIM_LLM_BASE_URL,
SIM_LLM_MODEL, optional SIM_LLM_API_KEY) — never hardcoded secrets or Runline
production budgets. Full 1,000+ generation runs at zero cost without this.
"""

from __future__ import annotations

import json
import logging
import os
import urllib.request
from typing import Any

logger = logging.getLogger(__name__)


def enrich_anchor_personas(
    personas: list[dict[str, Any]],
    *,
    max_anchors: int = 8,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Optionally enrich a small spotlight subset of personas via local/free OpenAI-compatible LLM."""
    if max_anchors <= 0:
        return personas, {"enabled": False, "enriched_count": 0, "reason": "max_anchors=0"}

    base_url = os.environ.get("SIM_LLM_BASE_URL", "").strip().rstrip("/")
    model = os.environ.get("SIM_LLM_MODEL", "").strip()
    api_key = os.environ.get("SIM_LLM_API_KEY", "").strip()

    if not base_url or not model:
        logger.info("SIM_LLM_BASE_URL or SIM_LLM_MODEL unset; skipping optional anchor enrichment.")
        return personas, {
            "enabled": False,
            "enriched_count": 0,
            "reason": "SIM_LLM_BASE_URL/SIM_LLM_MODEL not configured",
        }

    # Select diverse spotlight anchors across stances
    anchors: list[dict[str, Any]] = []
    seen_stances: set[str] = set()
    for p in personas:
        stance = p["standard_setting_posture"]["baseline_adoption_stance"]
        if stance not in seen_stances or len(anchors) < max_anchors:
            anchors.append(p)
            seen_stances.add(stance)
        if len(anchors) >= max_anchors:
            break

    enriched_count = 0
    endpoint = f"{base_url}/chat/completions"
    for p in anchors:
        prompt = (
            "Write a 1-sentence realistic researcher first-person reaction (max 35 words) "
            f"to Runline (runline.space) for a {p['career_stage']} in {p['discipline']} "
            f"using {p['current_tools']['eln']} + {p['current_tools']['stats']}, "
            f"region={p['region_access_status']}, stance={p['standard_setting_posture']['baseline_adoption_stance']}."
        )
        body = json.dumps(
            {
                "model": model,
                "messages": [{"role": "user", "content": prompt}],
                "temperature": 0.4,
                "max_tokens": 80,
            }
        ).encode("utf-8")
        headers = {"Content-Type": "application/json"}
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"

        try:
            req = urllib.request.Request(endpoint, data=body, headers=headers, method="POST")
            with urllib.request.urlopen(req, timeout=15.0) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            text = data["choices"][0]["message"]["content"].strip()
            if text:
                p["voice_profile"]["signature_quote"] = text
                p["voice_profile"]["llm_enriched"] = True
                enriched_count += 1
        except Exception as exc:
            logger.warning("Anchor enrichment failed for %s (%s); keeping deterministic quote.", p["id"], exc)
            break

    return personas, {
        "enabled": True,
        "endpoint": base_url,
        "model": model,
        "enriched_count": enriched_count,
    }
