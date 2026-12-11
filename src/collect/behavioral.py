"""Personality (OCEAN) & multi-platform social/forum behavioral collector.

Aggregates strictly anonymized topic/grievance counts from public social & forum
endpoints:
- Reddit (16 scientific/academic subreddits via public Arctic Shift archive)
- Stack Exchange public API (bioinformatics, stats/CrossValidated, biology, academia)
- Hacker News Algolia public API (Benchling, electronic lab notebooks, GraphPad Prism)
- GitHub public search API (Benchling, eLabFTW, RO-Crate issues)
- Scientific Discourse forums (Posit/RStudio Community, Galaxy Help, Jupyter Discourse)
- Mastodon public hashtag timelines (#openscience, #AcademicChatter, #bioinformatics, #rstats)

Never stores usernames, author handles, or raw PII; falls back cleanly to
data/seeds/behavioral_seed.json when offline or blocked.
"""

from __future__ import annotations

import logging
import re
import time
from pathlib import Path
from typing import Any

from src.config import RAW_DIR, SEEDS_DIR
from .http_utils import fetch_json, load_json_file, write_json_file

logger = logging.getLogger(__name__)

REDDIT_SUBREDDITS: tuple[str, ...] = (
    "labrats",
    "biotech",
    "microbiology",
    "GradSchool",
    "PhD",
    "AskAcademia",
    "statistics",
    "rstats",
    "bioinformatics",
    "biology",
    "biochemistry",
    "molecularbiology",
    "immunology",
    "datascience",
    "academia",
    "clinicalresearch",
)

STACK_EXCHANGE_SITES: tuple[str, ...] = (
    "bioinformatics",
    "stats",
    "biology",
    "academia",
)

HACKER_NEWS_QUERIES: tuple[tuple[str, str], ...] = (
    ("Benchling", "story"),
    ("electronic+lab+notebook", "comment"),
    ("GraphPad+Prism", "comment"),
    ("reproducibility+scientific+software", "story"),
)

DISCOURSE_FORUMS: tuple[tuple[str, str], ...] = (
    ("posit_community", "https://forum.posit.co/latest.json"),
    ("galaxy_help", "https://help.galaxyproject.org/latest.json"),
    ("jupyter_discourse", "https://discourse.jupyter.org/latest.json"),
)

MASTODON_HASHTAGS: tuple[str, ...] = (
    "openscience",
    "AcademicChatter",
    "bioinformatics",
    "rstats",
)

GITHUB_SEARCH_URL = (
    "https://api.github.com/search/issues?q=Benchling+OR+eLabFTW+OR+%22RO-Crate%22+in:title,body&per_page=30"
)

TOPIC_KEYWORDS: dict[str, tuple[str, ...]] = {
    "benchling_seat_creep_and_lock_in": ("benchling", "eln", "notebook", "subscription", "pricing", "seat", "vendor"),
    "graphpad_prism_license_cost": ("prism", "graphpad", "plot", "anova", "stats", "rstats", "ggplot", "spss"),
    "scattered_excel_and_usb_data": ("excel", "spreadsheet", "csv", "usb", "folder", "files", "backup"),
    "no_mobile_tablet_at_hood_or_coldroom": ("tablet", "ipad", "phone", "hood", "bench", "timer", "offline", "mobile"),
    "pi_demands_docx_or_pdf_reports": ("word", "docx", "report", "advisor", "pi", "thesis", "manuscript", "export"),
    "ai_ip_leak_and_false_positive_blocks": ("ai", "llm", "privacy", "ip", "confidential", "sequence", "hipaa", "unpublished"),
    "tool_fatigue_another_subscription": ("software", "tool", "switch", "fatigue", "migrate", "learn", "workflow"),
    "reproducibility_and_audit_trail_gaps": ("reproduc", "protocol", "audit", "qc", "replicate", "ro-crate", "provenance", "archive"),
}

_HTML_TAG_RE = re.compile(r"<[^>]+>")


def _strip_html(text: str) -> str:
    return _HTML_TAG_RE.sub(" ", text)


def _extract_topic_hits(texts: list[str]) -> dict[str, int]:
    """Count anonymized topic keyword hits without retaining raw text or authors."""
    hits = {tag: 0 for tag in TOPIC_KEYWORDS}
    for text in texts:
        lowered = text.lower()
        for tag, keywords in TOPIC_KEYWORDS.items():
            if any(kw in lowered for kw in keywords):
                hits[tag] += 1
    return hits


def collect_behavioral(
    *,
    live: bool = True,
    raw_dir: Path = RAW_DIR,
    seed_dir: Path = SEEDS_DIR,
) -> dict[str, Any]:
    """Collect behavioral & multi-platform community topic weights with graceful fallback."""
    seed_data = load_json_file(seed_dir / "behavioral_seed.json")
    result = dict(seed_data)
    result["collection_meta"] = {
        "collector": "behavioral",
        "mode": "fallback",
        "source": seed_data.get("source", "curated_seed"),
        "reason": "live_disabled" if not live else "not_attempted",
    }

    if not live:
        return result

    collected_snippets: list[str] = []
    platform_counts: dict[str, int] = {
        "reddit": 0,
        "stack_exchange": 0,
        "hacker_news": 0,
        "github_issues": 0,
        "discourse_forums": 0,
        "mastodon": 0,
    }
    sources_ok: list[str] = []
    errors: list[str] = []

    # 1. Reddit across 16 scientific/academic subreddits via public Arctic Shift archive
    for sub in REDDIT_SUBREDDITS:
        url = f"https://arctic-shift.photon-reddit.com/api/posts/search?subreddit={sub}&limit=50"
        try:
            payload = fetch_json(url, timeout=8.0)
            posts = payload.get("data", [])
            sub_count = 0
            for post in posts:
                if not isinstance(post, dict):
                    continue
                title = str(post.get("title", "")).strip()
                selftext = str(post.get("selftext", "")).strip()[:400]
                combined = f"{title} {selftext}".strip()
                if combined:
                    collected_snippets.append(combined)
                    sub_count += 1
            if sub_count > 0:
                platform_counts["reddit"] += sub_count
                sources_ok.append(f"reddit:r/{sub}")
            time.sleep(0.08)
        except Exception as exc:
            errors.append(f"reddit:r/{sub}: {exc}")

    # 2. Stack Exchange public Q&A forums
    for site in STACK_EXCHANGE_SITES:
        url = f"https://api.stackexchange.com/2.3/questions?pagesize=40&order=desc&sort=activity&site={site}"
        try:
            payload = fetch_json(url, timeout=8.0)
            items = payload.get("items", [])
            site_count = 0
            for item in items:
                if not isinstance(item, dict):
                    continue
                title = str(item.get("title", "")).strip()
                tags = " ".join(str(t) for t in item.get("tags", []))
                if title:
                    collected_snippets.append(f"{title} {tags}")
                    site_count += 1
            if site_count > 0:
                platform_counts["stack_exchange"] += site_count
                sources_ok.append(f"stackexchange:{site}")
        except Exception as exc:
            errors.append(f"stackexchange:{site}: {exc}")

    # 3. Hacker News stories & comments
    for query, tag in HACKER_NEWS_QUERIES:
        url = f"https://hn.algolia.com/api/v1/search?query={query}&tags={tag}&hitsPerPage=30"
        try:
            payload = fetch_json(url, timeout=8.0)
            hits = payload.get("hits", [])
            hn_count = 0
            for hit in hits:
                if not isinstance(hit, dict):
                    continue
                text = _strip_html(str(hit.get("title") or hit.get("comment_text") or "")).strip()[:400]
                if text:
                    collected_snippets.append(text)
                    hn_count += 1
            if hn_count > 0:
                platform_counts["hacker_news"] += hn_count
                sources_ok.append(f"hn:{query}")
        except Exception as exc:
            errors.append(f"hn:{query}: {exc}")

    # 4. Scientific Discourse forums (Posit/RStudio, Galaxy Help, Jupyter)
    for forum_name, url in DISCOURSE_FORUMS:
        try:
            payload = fetch_json(url, timeout=8.0)
            topics = payload.get("topic_list", {}).get("topics", [])
            f_count = 0
            for topic in topics:
                if isinstance(topic, dict) and topic.get("title"):
                    tags = " ".join(str(t) for t in topic.get("tags", []))
                    collected_snippets.append(f"{topic['title']} {tags}")
                    f_count += 1
            if f_count > 0:
                platform_counts["discourse_forums"] += f_count
                sources_ok.append(f"discourse:{forum_name}")
        except Exception as exc:
            errors.append(f"discourse:{forum_name}: {exc}")

    # 5. Mastodon public scientific hashtags
    for hashtag in MASTODON_HASHTAGS:
        url = f"https://mastodon.social/api/v1/timelines/tag/{hashtag}?limit=20"
        try:
            statuses = fetch_json(url, timeout=8.0)
            m_count = 0
            if isinstance(statuses, list):
                for status in statuses:
                    if isinstance(status, dict) and status.get("content"):
                        collected_snippets.append(_strip_html(str(status["content"]))[:350])
                        m_count += 1
            if m_count > 0:
                platform_counts["mastodon"] += m_count
                sources_ok.append(f"mastodon:#{hashtag}")
        except Exception as exc:
            errors.append(f"mastodon:#{hashtag}: {exc}")

    # 6. GitHub public scientific-tool issues
    try:
        gh_payload = fetch_json(GITHUB_SEARCH_URL, timeout=8.0)
        gh_items = gh_payload.get("items", [])
        gh_count = 0
        for item in gh_items:
            if isinstance(item, dict) and item.get("title"):
                body = str(item.get("body") or "")[:300]
                collected_snippets.append(f"{item['title']} {body}")
                gh_count += 1
        if gh_count > 0:
            platform_counts["github_issues"] += gh_count
            sources_ok.append("github:issues")
    except Exception as exc:
        errors.append(f"github:issues: {exc}")

    if not sources_ok:
        logger.warning(
            "Behavioral community live fetch failed (%s); falling back to %s.",
            "; ".join(errors[:4]) or "no records",
            seed_dir / "behavioral_seed.json",
        )
        result["collection_meta"] = {
            "collector": "behavioral",
            "mode": "fallback",
            "source": seed_data.get("source", "curated_seed"),
            "reason": "; ".join(errors[:4]) or "no_records",
        }
        return result

    topic_hits = _extract_topic_hits(collected_snippets)
    total_hits = sum(topic_hits.values())
    if total_hits > 0:
        updated_gripes = []
        for entry in seed_data["community_gripe_tags"]:
            tag = entry["tag"]
            emp = topic_hits.get(tag, 0) / total_hits
            blended_w = round(0.65 * entry["weight"] + 0.35 * emp, 6)
            updated_gripes.append({**entry, "weight": blended_w})
        norm = sum(g["weight"] for g in updated_gripes)
        for g in updated_gripes:
            g["weight"] = round(g["weight"] / norm, 6)
        result["community_gripe_tags"] = updated_gripes

    summary = {
        "platforms_item_counts": platform_counts,
        "sources_succeeded": sources_ok,
        "sources_failed_count": len(errors),
        "snippets_scanned": len(collected_snippets),
        "anonymized_topic_hits": topic_hits,
    }
    write_json_file(raw_dir / "community_signals_summary.json", summary)
    result["collection_meta"] = {
        "collector": "behavioral",
        "mode": "live_partial" if errors else "live",
        "source": "reddit+stackexchange+hackernews+discourse+mastodon+github + behavioral_seed",
        "snippets_scanned": len(collected_snippets),
        "platforms_item_counts": platform_counts,
        "raw_summary_path": str((raw_dir / "community_signals_summary.json").as_posix()),
    }
    logger.info(
        "Behavioral collector aggregated %d anonymized snippets across %s.",
        len(collected_snippets),
        platform_counts,
    )
    return result
