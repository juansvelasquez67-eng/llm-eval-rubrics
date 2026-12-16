"""LLM-as-judge for criteria code cannot check (tone, relevance, reasoning).

One criterion per call, binary verdict, short reason, temperature 0. Binary
pass/fail per criterion is easier to calibrate against humans than 1-10 scales.
"""
from __future__ import annotations

import json
import os

JUDGE_PROMPT = """You are grading one criterion of a rubric. Be strict and literal.

Task given to the model:
{task}

Source context the model had:
{context}

Model response:
{response}

Criterion: {criterion}

Answer ONLY with JSON: {{"pass": true|false, "reason": "<one sentence>"}}"""


class ClaudeJudge:
    def __init__(self, model: str | None = None):
        import anthropic

        self.client = anthropic.Anthropic()
        self.model = model or os.getenv("JUDGE_MODEL", "claude-sonnet-5-5")

    def grade(self, task: str, context: str, response: str, criterion: str) -> tuple[bool, str]:
        msg = self.client.messages.create(
            model=self.model, max_tokens=150, temperature=0,
            messages=[{"role": "user", "content": JUDGE_PROMPT.format(
                task=task, context=context, response=response, criterion=criterion)}])
        text = msg.content[0].text
        try:
            data = json.loads(text[text.find("{"): text.rfind("}") + 1])
            return bool(data["pass"]), str(data.get("reason", ""))
        except (ValueError, KeyError):
            return False, f"unparseable judge reply: {text[:80]!r}"


class KeywordJudge:
    """Offline stand-in so the pipeline runs without an API key. Uses the
    criterion's `offline_hint` keywords: pass if any appears in the response."""

    def __init__(self, hints: dict[str, list[str]]):
        self.hints = hints

    def grade(self, task, context, response, criterion):
        words = self.hints.get(criterion, [])
        hit = [w for w in words if w.lower() in response.lower()]
        return bool(hit), (f"offline hint matched: {hit[0]}" if hit else "offline hint not matched")
