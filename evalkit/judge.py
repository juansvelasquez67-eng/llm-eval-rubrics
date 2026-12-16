"""LLM-as-judge for criteria code cannot check (tone, relevance, reasoning).

One criterion per call, binary verdict, short reason. Binary pass/fail per
criterion is easier to calibrate against humans than 1-10 scales.

Every judge returns a `Verdict`. `status` is "pass", "fail" or "error": an error
(API failure, refusal, truncated or unparseable reply) is never counted as a
fail. The scorer leaves it out of the score and flags the response for review.
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass
from typing import Literal

DEFAULT_MODEL = "claude-haiku-5-5"

JUDGE_PROMPT = """You are grading one criterion of a rubric. Be strict and literal.

Task given to the model:
{task}

Source context the model had:
{context}

Model response:
{response}

Criterion: {criterion}

Decide whether the response meets the criterion. Give a one-sentence reason."""

# Same content, response shown before the task and context. Used by evalkit.sensitivity
# to check that the verdict does not depend on where the response sits in the prompt.
JUDGE_PROMPT_RESPONSE_FIRST = """You are grading one criterion of a rubric. Be strict and literal.

Model response:
{response}

Task given to the model:
{task}

Source context the model had:
{context}

Criterion: {criterion}

Decide whether the response meets the criterion. Give a one-sentence reason."""

# Structured output: the API guarantees the reply matches this schema.
VERDICT_SCHEMA = {
    "type": "object",
    "properties": {"pass": {"type": "boolean"}, "reason": {"type": "string"}},
    "required": ["pass", "reason"],
    "additionalProperties": False,
}


@dataclass(frozen=True)
class Verdict:
    status: Literal["pass", "fail", "error"]
    reason: str

    @property
    def passed(self) -> bool:
        return self.status == "pass"


class ClaudeJudge:
    """Judge backed by the Anthropic Messages API.

    No temperature/top_p/top_k: current models reject non-default sampling
    parameters. Determinism comes from the binary, schema-constrained answer.
    `client` can be injected (tests use a fake one)."""

    def __init__(self, model: str | None = None, client=None, max_tokens: int = 1024,
                 template: str = JUDGE_PROMPT):
        if client is None:
            import anthropic

            client = anthropic.Anthropic()
        self.client = client
        self.model = model or os.getenv("JUDGE_MODEL", DEFAULT_MODEL)
        self.max_tokens = max_tokens
        self.template = template

    def grade(self, task: str, context: str, response: str, criterion: str) -> Verdict:
        try:
            msg = self.client.messages.create(
                model=self.model,
                max_tokens=self.max_tokens,
                messages=[{"role": "user", "content": self.template.format(
                    task=task, context=context, response=response, criterion=criterion)}],
                output_config={"format": {"type": "json_schema", "schema": VERDICT_SCHEMA}},
            )
        except Exception as e:  # network, auth, rate limit, bad request: infra, not a verdict
            return Verdict("error", f"judge call failed: {type(e).__name__}: {str(e)[:120]}")
        return parse_reply(msg)


def parse_reply(msg) -> Verdict:
    """Turn a Messages API reply into a Verdict. Only `text` blocks are read
    (a reply can also hold thinking or other blocks)."""
    if msg.stop_reason in ("max_tokens", "refusal", "model_context_window_exceeded"):
        return Verdict("error", f"judge stopped early (stop_reason={msg.stop_reason}); needs human review")
    text = "".join(b.text for b in msg.content if getattr(b, "type", None) == "text").strip()
    try:
        data = json.loads(text[text.find("{"): text.rfind("}") + 1])
        if not isinstance(data.get("pass"), bool):
            raise ValueError("'pass' is not a boolean")
    except (ValueError, AttributeError) as e:
        return Verdict("error", f"unparseable judge reply ({e}): {text[:80]!r}")
    return Verdict("pass" if data["pass"] else "fail", str(data.get("reason", "")))


class KeywordJudge:
    """Offline stand-in so the pipeline runs without an API key. Uses the
    criterion's `offline_hint` keywords: pass if any appears in the response."""

    def __init__(self, hints: dict[str, list[str]]):
        self.hints = hints

    def grade(self, task, context, response, criterion) -> Verdict:
        words = self.hints.get(criterion, [])
        hit = [w for w in words if w.lower() in response.lower()]
        return Verdict("pass", f"offline hint matched: {hit[0]}") if hit else Verdict("fail", "offline hint not matched")
