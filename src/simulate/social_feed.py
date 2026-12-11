"""OASIS / MiroFish-inspired social feed, multi-turn reply threads, upvotes, follow graph,
and optional live LLM dialogue generator.

Strictly isolated from proprietary Runline code and production budgets:
- Live LLM calls only run when explicitly enabled AND user-configured env vars
  (`SIM_LLM_BASE_URL`, `SIM_LLM_MODEL`, optional `SIM_LLM_API_KEY`) are set.
- Falls back cleanly to persona-grounded deterministic posts & replies when offline
  or unconfigured.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
import json
import logging
import os
import random
import urllib.request
from typing import Any

logger = logging.getLogger(__name__)


@dataclass
class FeedReply:
    """A reply/rebuttal attached to a FeedPost."""

    reply_id: str
    round_idx: int
    author_id: str
    author_name: str
    author_role: str
    author_sector: str
    stance: str
    sentiment: float
    content: str
    llm_generated: bool = False


@dataclass
class FeedPost:
    """A social/forum post in the OASIS-inspired simulation feed."""

    post_id: str
    round_idx: int
    author_id: str
    author_name: str
    author_role: str
    author_sector: str
    author_discipline: str
    author_topology: str
    stance: str
    topic_tag: str
    sentiment: float
    content: str
    upvotes: int = 0
    downvotes: int = 0
    replies: list[FeedReply] = field(default_factory=list)
    llm_generated: bool = False

    def net_engagement(self) -> float:
        return float(self.upvotes - 0.5 * self.downvotes + 1.5 * len(self.replies))

    def to_dict(self) -> dict[str, Any]:
        return {
            "post_id": self.post_id,
            "round": self.round_idx,
            "author_id": self.author_id,
            "author_name": self.author_name,
            "author_role": self.author_role,
            "author_sector": self.author_sector,
            "author_discipline": self.author_discipline,
            "author_topology": self.author_topology,
            "stance": self.stance,
            "topic_tag": self.topic_tag,
            "sentiment": self.sentiment,
            "content": self.content,
            "upvotes": self.upvotes,
            "downvotes": self.downvotes,
            "llm_generated": self.llm_generated,
            "replies": [
                {
                    "reply_id": r.reply_id,
                    "round": r.round_idx,
                    "author_id": r.author_id,
                    "author_name": r.author_name,
                    "author_role": r.author_role,
                    "author_sector": r.author_sector,
                    "stance": r.stance,
                    "sentiment": r.sentiment,
                    "content": r.content,
                    "llm_generated": r.llm_generated,
                }
                for r in self.replies
            ],
        }


class SocialNetwork:
    """Maintains follow graph, ranked posts, upvotes, replies, and word-of-mouth metrics."""

    def __init__(
        self,
        personas: list[dict[str, Any]],
        rng: random.Random,
        *,
        brief_context: dict[str, Any] | None = None,
    ) -> None:
        self.posts: list[FeedPost] = []
        self.brief_context: dict[str, Any] = brief_context or {}
        self.following: dict[str, set[str]] = defaultdict(set)
        self.follow_edges_formed: int = 0
        self.total_upvotes: int = 0
        self.total_downvotes: int = 0
        self.llm_generated_turns: int = 0
        self._post_seq = 0
        self._reply_seq = 0

        # Seed sparse initial follow edges within disciplines & roles
        by_disc: dict[str, list[str]] = defaultdict(list)
        for p in personas:
            by_disc[p["discipline"]].append(p["id"])
        for pids in by_disc.values():
            if len(pids) < 2:
                continue
            sample_cap = min(len(pids), 400)
            for pid in pids[:sample_cap]:
                peers = rng.sample(pids, k=min(3, len(pids)))
                for target in peers:
                    if target != pid:
                        self.following[pid].add(target)

    def rank_feed_for_agent(
        self,
        persona: dict[str, Any],
        *,
        current_round: int,
        top_k: int = 4,
    ) -> list[FeedPost]:
        """OASIS-inspired recsys feed ranker (recency + engagement + follow + discipline match)."""
        if not self.posts:
            return []
        pid = persona["id"]
        followed = self.following.get(pid, set())
        disc = persona["discipline"]
        sector = persona.get("sector", "academic")

        scored: list[tuple[float, FeedPost]] = []
        for post in self.posts[-80:]:
            recency = 1.0 / (1.0 + max(0, current_round - post.round_idx))
            eng = min(2.0, 0.25 * max(0.0, post.net_engagement()))
            follow_boost = 1.1 if post.author_id in followed else 0.0
            disc_boost = 0.65 if post.author_discipline == disc else 0.0
            sector_boost = 0.35 if post.author_sector == sector else 0.0
            score = 1.4 * recency + eng + follow_boost + disc_boost + sector_boost
            scored.append((score, post))

        scored.sort(key=lambda item: -item[0])
        return [post for _, post in scored[:top_k]]

    def interact_with_feed(
        self,
        persona: dict[str, Any],
        ev: dict[str, Any],
        ranked_posts: list[FeedPost],
        *,
        round_idx: int,
        rng: random.Random,
        allow_reply: bool = True,
        enable_llm_dialogue: bool = False,
        llm_budget_remaining: int = 0,
    ) -> tuple[float, int]:
        """Agent reads ranked posts, upvotes/downvotes, follows, and optionally replies."""
        if not ranked_posts:
            return 0.50, 0

        pid = persona["id"]
        agent_op = float(ev["opinion_score"])
        weighted_sum = 0.0
        weight_total = 0.0
        llm_used = 0

        for post in ranked_posts:
            # Upvote / downvote / follow mechanics
            diff = post.sentiment - agent_op
            if abs(diff) <= 0.18:
                post.upvotes += 1
                self.total_upvotes += 1
                if post.author_id != pid and post.author_id not in self.following[pid] and rng.random() < 0.35:
                    self.following[pid].add(post.author_id)
                    self.follow_edges_formed += 1
            elif abs(diff) >= 0.34:
                post.downvotes += 1
                self.total_downvotes += 1

            # Weight post sentiment by engagement & affinity
            w = 1.0 + min(1.5, 0.2 * max(0, post.upvotes)) + (0.4 if post.author_discipline == persona["discipline"] else 0.0)
            weighted_sum += post.sentiment * w
            weight_total += w

        # Multi-turn reply/debate on the highest-salience post when agent disagrees or strongly agrees
        if allow_reply and ranked_posts and ev["action"] in ("post", "read") and rng.random() < 0.42:
            target_post = ranked_posts[0]
            if target_post.author_id != pid:
                use_llm = enable_llm_dialogue and llm_budget_remaining > 0
                reply_text, is_llm = generate_post_or_reply_text(
                    persona,
                    ev,
                    parent_post=target_post,
                    use_llm=use_llm,
                    brief_context=self.brief_context,
                )
                if is_llm:
                    llm_used += 1
                    self.llm_generated_turns += 1
                self._reply_seq += 1
                target_post.replies.append(
                    FeedReply(
                        reply_id=f"R-{self._reply_seq:05d}",
                        round_idx=round_idx,
                        author_id=pid,
                        author_name=persona["name"],
                        author_role=persona["career_stage"],
                        author_sector=persona.get("sector", "academic"),
                        stance=_stance_label(ev),
                        sentiment=agent_op,
                        content=reply_text,
                        llm_generated=is_llm,
                    )
                )

        personalized_sentiment = round(weighted_sum / max(weight_total, 1e-6), 3)
        return personalized_sentiment, llm_used

    def publish_post(
        self,
        persona: dict[str, Any],
        ev: dict[str, Any],
        *,
        round_idx: int,
        enable_llm_dialogue: bool = False,
        llm_budget_remaining: int = 0,
    ) -> tuple[FeedPost, int]:
        """Publish a new post from an active `post` agent."""
        use_llm = enable_llm_dialogue and llm_budget_remaining > 0
        text, is_llm = generate_post_or_reply_text(
            persona,
            ev,
            parent_post=None,
            use_llm=use_llm,
            brief_context=self.brief_context,
        )
        llm_used = 1 if is_llm else 0
        if is_llm:
            self.llm_generated_turns += 1

        self._post_seq += 1
        post = FeedPost(
            post_id=f"P-R{round_idx}-{self._post_seq:04d}",
            round_idx=round_idx,
            author_id=persona["id"],
            author_name=persona["name"],
            author_role=persona["career_stage"],
            author_sector=persona.get("sector", "academic"),
            author_discipline=persona["discipline"],
            author_topology=ev.get("adoption_topology", "unknown"),
            stance=_stance_label(ev),
            topic_tag=ev.get("top_objection", "none"),
            sentiment=float(ev["opinion_score"]),
            content=text,
            llm_generated=is_llm,
        )
        self.posts.append(post)
        return post, llm_used

    def summarize(self, *, top_n: int = 5) -> dict[str, Any]:
        top_posts = sorted(
            self.posts,
            key=lambda p: (p.net_engagement(), len(p.replies), p.upvotes),
            reverse=True,
        )[:top_n]
        return {
            "total_posts": len(self.posts),
            "total_replies": sum(len(p.replies) for p in self.posts),
            "total_upvotes": self.total_upvotes,
            "total_downvotes": self.total_downvotes,
            "follow_edges_formed": self.follow_edges_formed,
            "llm_generated_turns": self.llm_generated_turns,
            "top_debated_threads": [p.to_dict() for p in top_posts],
        }


def _stance_label(ev: dict[str, Any]) -> str:
    if ev.get("hard_blockers"):
        return "blocked_skeptic"
    if ev.get("pro_conversion_intent"):
        return "pro_advocate"
    if ev.get("signup_intent") == "community_free_signup":
        return "community_evaluator"
    return "wait_and_see_skeptic"


def _deterministic_post_or_reply(
    persona: dict[str, Any],
    ev: dict[str, Any],
    *,
    parent_post: FeedPost | None,
    brief_context: dict[str, Any] | None = None,
) -> str:
    role = persona["career_stage"].replace("_", " ")
    disc = persona["discipline"].replace("_", " ")
    hooks = ", ".join(h.replace("_", " ") for h in persona["runline_feature_interests"]["primary_hook_features"][:2])
    top_obj = ev.get("top_objection", "none").replace("_", " ")
    tier = ev.get("evaluated_tier", "status_quo_no_signup").replace("_", " ")
    brief_tag = (
        f" on '{brief_context['title']}'"
        if brief_context and brief_context.get("provided") and brief_context.get("title")
        else ""
    )

    if parent_post is not None:
        if ev.get("hard_blockers"):
            return (
                f"Replying to {parent_post.author_name}{brief_tag}: I want {hooks} too, but as a {role} in {disc} "
                f"we hit a hard blocker ({top_obj}) before we can onboard."
            )
        if abs(float(ev["opinion_score"]) - parent_post.sentiment) >= 0.25:
            return (
                f"Respectful pushback on {parent_post.author_name}{brief_tag}: coming from {persona['current_tools']['eln']} "
                f"+ {persona['current_tools']['stats']}, my friction is {top_obj}; "
                f"I'm staying at {tier} until that improves."
            )
        return (
            f"Agreed with {parent_post.author_name}{brief_tag}—for a {role} in {disc}, {hooks} and verifiable "
            f"RO-Crate/BagIt exports beat fragmented folders (current posture: {tier})."
        )

    if ev.get("hard_blockers"):
        return (
            f"Reading Runline's brief{brief_tag} as a {role} in {disc}: {hooks} look sharp, "
            f"but {top_obj} is an immediate stop-gate for us."
        )
    if ev.get("pro_conversion_intent"):
        return (
            f"Testing Runline on {tier} after reading{brief_tag}: {hooks} beat juggling {persona['current_tools']['eln']} and "
            f"{persona['current_tools']['stats']}—and RO-Crate/BagIt exports remove lock-in worry."
        )
    return (
        f"Evaluating Runline{brief_tag} for {hooks} ({disc}, {role}), though {top_obj} keeps me cautious "
        f"compared to {persona['current_tools']['eln']}."
    )


def _call_openai_compatible_llm(prompt: str) -> str | None:
    """Call user-configured local/free OpenAI-compatible endpoint if present."""
    base_url = os.environ.get("SIM_LLM_BASE_URL", "").strip().rstrip("/")
    model = os.environ.get("SIM_LLM_MODEL", "").strip()
    api_key = os.environ.get("SIM_LLM_API_KEY", "").strip()
    if not base_url or not model:
        return None

    endpoint = f"{base_url}/chat/completions"
    body = json.dumps(
        {
            "model": model,
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "You simulate a real scientific researcher posting concisely (1-2 sentences, max 45 words) "
                        "on a forum/social feed about Runline (runline.space). Stay strictly in persona."
                    ),
                },
                {"role": "user", "content": prompt},
            ],
            "temperature": 0.6,
            "max_tokens": 110,
        }
    ).encode("utf-8")
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"

    req = urllib.request.Request(endpoint, data=body, headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=15.0) as resp:
        payload = json.loads(resp.read().decode("utf-8"))
    content = str(payload["choices"][0]["message"]["content"]).strip()
    return content or None


def generate_post_or_reply_text(
    persona: dict[str, Any],
    ev: dict[str, Any],
    *,
    parent_post: FeedPost | None,
    use_llm: bool,
    brief_context: dict[str, Any] | None = None,
) -> tuple[str, bool]:
    """Generate a forum post or reply via optional live LLM, falling back cleanly."""
    if use_llm:
        hooks = ", ".join(persona["runline_feature_interests"]["primary_hook_features"][:2])
        prompt = (
            f"Persona: {persona['career_stage']} ({persona.get('sector')}) in {persona['discipline']} "
            f"at {persona['institution_type']}. Current tools: {persona['current_tools']['eln']} + "
            f"{persona['current_tools']['stats']}. Topology: {ev.get('adoption_topology')}. "
            f"Tier posture: {ev.get('evaluated_tier')}. Hard blockers: {ev.get('hard_blockers')}. "
            f"Tolerable friction: {ev.get('tolerable_frictions')[:2]}. Hook features: {hooks}."
        )
        if brief_context and brief_context.get("provided") and brief_context.get("excerpt"):
            prompt += f"\nSeed Content/Report Under Review:\n\"\"\"{brief_context['excerpt']}\"\"\""
        if parent_post is not None:
            prompt += (
                f"\nReply directly to {parent_post.author_role} ({parent_post.author_sector}) who wrote: "
                f"\"{parent_post.content}\""
            )
        else:
            prompt += "\nWrite a concise opening post sharing your honest reaction to the report/content above."

        try:
            text = _call_openai_compatible_llm(prompt)
            if text:
                return text, True
        except Exception as exc:
            logger.warning("Live LLM turn failed (%s); falling back to deterministic post.", exc)

    return _deterministic_post_or_reply(
        persona,
        ev,
        parent_post=parent_post,
        brief_context=brief_context,
    ), False
