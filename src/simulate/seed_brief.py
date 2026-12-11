"""MiroFish-style seed content & report parser for scenario-driven simulation runs.

Allows feeding a launch post, product update report, pricing announcement, or feature spec
into `runline-simulator` without live site auditing: parses positive product claims,
highlighted workflows, and concise prompt context for social-feed & LLM agent reactions.
"""

from __future__ import annotations

import re
from typing import Any

# Local negation window prevents current-limitation disclaimers from enabling shocks,
# while allowing compound phrases like "no-signup sandbox".
_NEGATION_RE = re.compile(
    r"\b(?:no(?!-?\s*signup)|not|without|lack(?:ing)?|missing|blocked|coming soon|unavailable|u\.?s\.?-only)\b",
    re.IGNORECASE,
)


def _has_positive_claim(clauses: list[str], pattern: re.Pattern[str]) -> bool:
    for clause in clauses:
        m = pattern.search(clause)
        if not m:
            continue
        window_start = max(0, m.start() - 48)
        window_end = min(len(clause), m.end() + 32)
        if not _NEGATION_RE.search(clause[window_start:window_end]):
            return True
    return False


def parse_seed_brief(text: str | None) -> dict[str, Any]:
    """Extract structured claims, inferred shocks, focus themes, and prompt excerpt from seed content."""
    cleaned = (text or "").strip()
    if not cleaned:
        return {
            "provided": False,
            "title": "Baseline Runline Public Posture",
            "word_count": 0,
            "excerpt": "",
            "inferred_shocks": [],
            "highlighted_themes": [],
        }

    lines = [ln.strip() for ln in cleaned.splitlines() if ln.strip()]
    first_line = lines[0].lstrip("#").strip() if lines else "Custom Runline Brief"
    title = first_line[:96] + ("..." if len(first_line) > 96 else "")
    words = cleaned.split()
    excerpt = cleaned[:900].strip() + ("..." if len(cleaned) > 900 else "")

    normalized = re.sub(r"\.docx\b", " docx", cleaned, flags=re.IGNORECASE)
    sentences = [s.strip() for s in re.split(r"[.!?\n;]+", normalized) if s.strip()]

    claim_patterns: list[tuple[str, re.Pattern[str]]] = [
        (
            "lift_geo_block",
            re.compile(r"\b(?:eu|europe|uk|eea|global access|international|lift(?:ed)? geo[- ]?block|worldwide)\b", re.I),
        ),
        (
            "launch_lab_and_compliance_tiers",
            re.compile(r"\b(?:lab pro|lab tier|team tier|soc\s*2|part\s*11|21\s*cfr|gxp|enterprise\s*/?\s*campus)\b", re.I),
        ),
        (
            "enable_hipaa_baa",
            re.compile(r"\b(?:hipaa|phi support|business associate agreement|baa)\b", re.I),
        ),
        (
            "ship_docx_and_mobile_offline",
            re.compile(r"\b(?:\.docx|docx export|word export|mobile app|tablet|offline mode)\b", re.I),
        ),
        (
            "tune_justin_and_quantify",
            re.compile(r"\b(?:false[- ]?positive|justin.*(?:redaction|local|privacy)|multi-run bundle)\b", re.I),
        ),
        (
            "pro_price_drop_12",
            re.compile(r"(?:\$12\s*/\s*mo|\$120\s*/\s*yr|student pricing|price drop)", re.I),
        ),
        (
            "no_signup_interactive_sandbox",
            re.compile(r"\b(?:no[- ]?signup|instant sandbox|try without (?:an? )?account|interactive demo)\b", re.I),
        ),
        (
            "summer_semester_launch_window",
            re.compile(r"\b(?:summer launch|summer migration|may[- ]aug)\b", re.I),
        ),
    ]
    inferred_shocks = [name for name, pat in claim_patterns if _has_positive_claim(sentences, pat)]

    theme_patterns: list[tuple[str, re.Pattern[str]]] = [
        ("quantify_stats_plotting", re.compile(r"\b(?:quantify|graphpad|prism|anova|curve|stats|plot)\b", re.I)),
        ("open_verifiable_exports", re.compile(r"\b(?:ro-crate|bagit|run certificate|open export|lock-in)\b", re.I)),
        ("analyzer_literature", re.compile(r"\b(?:analyzer|literature|paper|elicit|scispace|consensus)\b", re.I)),
        ("protocols_and_timers", re.compile(r"\b(?:protocol|timer|bench execution|notebook)\b", re.I)),
        ("justin_ai", re.compile(r"\b(?:justin|ai assistant|copilot)\b", re.I)),
        ("pricing_and_tiers", re.compile(r"\b(?:\$18|\$12|pricing|credits|community|pro trial|lab tier)\b", re.I)),
    ]
    highlighted_themes = [name for name, pat in theme_patterns if pat.search(cleaned)]

    return {
        "provided": True,
        "title": title,
        "word_count": len(words),
        "excerpt": excerpt,
        "inferred_shocks": inferred_shocks,
        "highlighted_themes": highlighted_themes,
    }
