"""ClaudeJudge against a fake Anthropic client: no API key, no network."""
from types import SimpleNamespace as NS

import pytest

from evalkit.judge import ClaudeJudge, KeywordJudge, Verdict, parse_reply
from evalkit.run import score_response


def reply(*blocks, stop_reason="end_turn"):
    return NS(content=list(blocks), stop_reason=stop_reason)


def text(t):
    return NS(type="text", text=t)


class FakeClient:
    def __init__(self, result):
        self.result, self.calls = result, []
        self.messages = self

    def create(self, **kwargs):
        self.calls.append(kwargs)
        if isinstance(self.result, Exception):
            raise self.result
        return self.result


def grade(result):
    client = FakeClient(result)
    return ClaudeJudge(model="claude-haiku-5-5", client=client).grade("t", "c", "r", "crit"), client


def test_valid_json_pass_and_fail():
    assert grade(reply(text('{"pass": true, "reason": "ok"}')))[0] == Verdict("pass", "ok")
    assert grade(reply(text('{"pass": false, "reason": "generic"}')))[0] == Verdict("fail", "generic")


def test_request_uses_structured_output_and_no_sampling_params():
    _, client = grade(reply(text('{"pass": true, "reason": "ok"}')))
    kw = client.calls[0]
    assert kw["output_config"]["format"]["type"] == "json_schema"
    assert kw["max_tokens"] >= 1024
    assert not {"temperature", "top_p", "top_k"} & kw.keys()


def test_only_text_blocks_are_read():
    thinking = NS(type="thinking", thinking="let me think {not json}")
    v, _ = grade(reply(thinking, text('{"pass": true, "reason": "ok"}')))
    assert v.status == "pass"


@pytest.mark.parametrize("stop", ["max_tokens", "refusal"])
def test_truncated_or_refused_reply_is_an_error_not_a_fail(stop):
    v, _ = grade(reply(text('{"pass": tr'), stop_reason=stop))
    assert v.status == "error" and stop in v.reason


@pytest.mark.parametrize("body", ["I think it passes.", '{"pass": "yes"}', ""])
def test_garbage_reply_is_an_error(body):
    assert grade(reply(text(body)))[0].status == "error"


def test_api_exception_is_an_error():
    v, _ = grade(RuntimeError("503 overloaded"))
    assert v.status == "error" and "RuntimeError" in v.reason


def test_parse_reply_ignores_prose_around_json():
    assert parse_reply(reply(text('Verdict: {"pass": true, "reason": "fine"}'))).passed


def test_judge_errors_are_excluded_from_the_score_and_flagged():
    rubric = {"criteria": [
        {"id": "len", "weight": 1, "description": "short", "check": {"name": "word_limit", "params": {"max_words": 50}}},
        {"id": "tone", "weight": 3, "description": "tone"}]}
    task = {"prompt": "p", "context": "c"}
    broken = ClaudeJudge(client=FakeClient(reply(text("oops"), stop_reason="max_tokens")))
    r = score_response(task, rubric, "A short answer.", broken)
    assert r["score"] == 1.0 and r["needs_review"] and r["errors"] == ["tone"]
    # Same response, offline judge that fails the criterion: now it counts.
    r2 = score_response(task, rubric, "A short answer.", KeywordJudge({"tone": ["zzz"]}))
    assert r2["score"] == 0.25 and not r2["needs_review"]
