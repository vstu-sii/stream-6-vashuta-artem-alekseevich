"""Reproduce the paired comparison offline from the frozen ChatGPT texts."""

import hashlib
import json
from pathlib import Path

from lab1_eval import validate

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/experiments/lab2"


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def verify(path, digest):
    if hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest() != digest:
        raise ValueError(f"Checksum mismatch: {path}")


def inspect_answer(answer, expected, snapshot):
    messages = {m["message_id"]: m["text"] for m in snapshot["messages"]}
    items = answer["items"]
    keys = [x["key"] for x in items]
    questions = answer["clarifications"]
    entries = items + questions
    links = {k for q in questions for k in q["related_keys"]}
    pending = {x["key"] for x in items if x["state"] == "needs_clarification"}
    return {
        "ids": all(keys.count(x["key"]) == 1 for x in snapshot["confirmed"]["items"]),
        "states": sorted((x["key"], x["state"]) for x in items)
        == sorted((x["key"], x["state"]) for x in expected["items"]),
        "changes": all(
            sorted(answer["changes"][k]) == sorted(v) for k, v in expected["changes"].items()
        ),
        "questions": len(questions) == len(expected["clarifications"]) and links == pending,
        "sources": all(
            entry["sources"]
            and all(s["quote"] in messages.get(s["message_id"], "") for s in entry["sources"])
            for entry in entries
        ),
    }


def evaluate():
    manifest = load(DATA / "manifest.json")
    for filename, digest in manifest["approved"].items():
        verify(DATA / filename, digest)
    inputs = load(DATA / "inputs.json")
    expected = load(DATA / "expected.json")
    schema = load(ROOT / "schemas/lab1-output.schema.json")
    logs = [json.loads(line) for line in (DATA / "collection.jsonl").read_text().splitlines()]
    rows = {}
    for index, (run, log) in enumerate(zip(manifest["runs"], logs, strict=True)):
        request = DATA / run["file"]
        prompt, case = request.stem.split("_")
        if log["index"] != index or log["file"] != run["file"] or request.stem in rows:
            raise ValueError(f"Inconsistent collection log: {request}")
        verify(request, run["sha256"])
        template = ROOT / f"prompts/lab2/{prompt}.txt"
        verify(template, run["prompt_sha256"])
        prefix, body = request.read_text(encoding="utf-8").split("\n\nПЕРЕПИСКА\n")
        if (
            prefix != template.read_text(encoding="utf-8").rstrip()
            or json.loads(body) != inputs[case]
        ):
            raise ValueError(f"Input differs from approved pair: {case}")
        path = DATA / "responses" / request.name
        checks = dict.fromkeys(
            ["schema", "ids", "states", "changes", "questions", "sources"], False
        )
        try:
            answer = load(path)
        except json.JSONDecodeError:
            answer = None
        if not validate(answer, schema):
            checks.update(schema=True, **inspect_answer(answer, expected[case], inputs[case]))
        rows[request.stem] = {
            **checks,
            "all": all(checks.values()),
            "sha256": hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest(),
        }
    if set(rows) != {f"{p}_S{s}.{i}" for p in ("P1", "P2") for s in range(1, 7) for i in (1, 2)}:
        raise ValueError("Expected 12 complete pairs")
    counts = {}
    for prompt in ("P1", "P2"):
        subset = [r for k, r in rows.items() if k.startswith(prompt + "_")]
        counts[prompt] = {
            key: sum(row[key] for row in subset) for key in subset[0] if key != "sha256"
        }
    return {"counts": counts, "runs": rows}


if __name__ == "__main__":
    print(json.dumps(evaluate(), indent=2))
