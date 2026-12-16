"""promptfoo test generator: one test case per task in tasks/*.json.

promptfooconfig.yaml loads it with `tests: file://promptfoo_tests.py:generate_tests`,
so prompts and contexts live only in tasks/ and the two runners cannot drift apart.
"""
import json
from pathlib import Path

ROOT = Path(__file__).parent


def generate_tests(config=None):
    tests = []
    for path in sorted((ROOT / "tasks").glob("*.json")):
        task = json.loads(path.read_text())
        tests.append({
            "description": path.stem,
            "vars": {"task_file": f"tasks/{path.name}", "prompt": task["prompt"], "context": task["context"]},
        })
    return tests
