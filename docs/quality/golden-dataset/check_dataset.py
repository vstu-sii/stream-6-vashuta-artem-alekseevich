"""Validate the golden dataset, not the AI model."""
import argparse
import json
from collections import Counter
from pathlib import Path


STATES = {"active", "changed", "cancelled", "needs_clarification"}
KINDS = {"edit", "requirement"}
DATA = Path(__file__).with_name("examples.jsonl")
UC_IDS = {"UC-02", "UC-03", "UC-04"}


def accepted_state(state):
    return "active" if state == "changed" else state


def check(path=DATA, final=False):
    errors, pending, cases = [], [], []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        try:
            cases.append(json.loads(line))
        except json.JSONDecodeError as exc:
            errors.append(f"Line {number}: {exc}")
    ids = set()
    for case in cases:
        name = case.get("id", "?")

        def require(condition, description):
            if not condition:
                errors.append(f"{name}: {description}")

        require(name not in ids, "duplicate case ID")
        ids.add(name)
        require(case.get("split") in {"dev", "test"}, "invalid split")
        scenarios = case.get("scenario_refs", [])
        require(bool(scenarios), "missing draft scenario")
        refs = case.get("uc_refs", [])
        expected_refs = {"UC-02"}
        if len(case["expected_versions"]) > 1:
            expected_refs.add("UC-03")
        if set(scenarios) & {"S4", "S5"}:
            expected_refs.add("UC-04")
        require(len(refs) == len(set(refs)) and set(refs) <= UC_IDS, "invalid UC references")
        require(set(refs) == expected_refs, "UC references do not match case coverage")
        require(case.get("review_status") in {"pending", "approved"}, "invalid review status")
        require(case.get("source_type") in {"reconstructed", "synthetic", "real_anonymized"}, "invalid origin")
        if not case.get("uc_refs") or case.get("review_status") != "approved":
            pending.append(name)
        messages = case["messages"]
        versions = case["expected_versions"]
        message_ids = [m["id"] for m in messages]
        batches = [m["batch"] for m in messages]
        require(bool(messages) and len(message_ids) == len(set(message_ids)), "empty/duplicate messages")
        require(batches == sorted(batches) and set(batches) == set(range(1, len(versions) + 1)), "invalid batches")
        for m in messages:
            require(m["author"] in {"client", "designer"} and bool(m["author_id"]) and bool(m["text"].strip()), "invalid message")
        previous = {}
        for n, version in enumerate(versions, 1):
            require(version["after_batch"] == n, "version order")
            require(bool(version["summary_points"]), "empty summary reference")
            allowed = {m["id"] for m in messages if m["batch"] <= n}
            items = version["items"]
            current = {i["key"]: i for i in items}
            require(len(current) == len(items), "duplicate item key")
            for i in items:
                require(i["state"] in STATES and i["kind"] in KINDS, "invalid item kind/state")
                require(bool(i["source"]) and set(i["source"]) <= allowed, "missing or future source")
                require(bool(i["element"].strip()) and bool(i["action"].strip()), "empty item")
            questions = version["clarifications"]
            require(len({q["key"] for q in questions}) == len(questions), "duplicate question")
            for q in questions:
                require(q["kind"] in {"missing_info", "ambiguity"} and isinstance(q["critical"], bool), "invalid clarification")
                require(set(q["item_keys"]) <= current.keys() and bool(q["question"].strip()), "invalid clarification link/text")
                require(bool(q.get("source")) and set(q["source"]) <= allowed, "missing or future clarification source")
            for i in items:
                if i["state"] == "needs_clarification":
                    require(any(i["key"] in q["item_keys"] for q in questions), "ambiguous item without question")
            changes = version["changes"]
            require(set(changes) == {"added", "changed", "cancelled"}, "invalid changes structure")
            flat = [k for values in changes.values() for k in values]
            require(len(flat) == len(set(flat)), "duplicate change key")
            if n == 1:
                require(not flat, "first version must not have a delta")
            else:
                require(previous.keys() <= current.keys(), "previous item disappeared from history")
                require(set(changes["added"]) == current.keys() - previous.keys(), "wrong added delta")
                expected_cancel = {k for k in previous.keys() & current.keys() if previous[k]["state"] != "cancelled" and current[k]["state"] == "cancelled"}
                require(set(changes["cancelled"]) == expected_cancel, "wrong cancelled delta")
                expected_change = {k for k in previous.keys() & current.keys() if (previous[k]["action"], accepted_state(previous[k]["state"])) != (current[k]["action"], current[k]["state"]) and k not in expected_cancel}
                require(set(changes["changed"]) == expected_change, "wrong changed delta")
            previous = current
    count = len(cases)
    multi = sum(len(c["expected_versions"]) > 1 for c in cases)
    edge = sum(c["edge_case"] for c in cases)
    if not 30 <= count <= 50:
        errors.append("Dataset must contain 30–50 cases")
    if multi < 15:
        errors.append("Team criterion: at least 15 multi-batch cases required")
    if edge * 3 < count:
        errors.append("Team criterion: at least one third of cases must be edge cases")
    uc_counts = Counter(ref for c in cases for ref in c.get("uc_refs", []))
    if set(uc_counts) != UC_IDS:
        errors.append("Missing coverage of UC-02, UC-03 or UC-04")
    split_coverage = {
        split: sorted({ref for c in cases if c.get("split") == split for ref in c.get("uc_refs", [])})
        for split in ("dev", "test")
    }
    for split, refs in split_coverage.items():
        if set(refs) != UC_IDS:
            errors.append(f"Missing UC coverage in {split}")
    lab1_dev = {"GD-001", "GD-003", "GD-004", "GD-006", "GD-011", "GD-012"}
    if not lab1_dev <= {c["id"] for c in cases if c.get("split") == "dev"}:
        errors.append("Lab1 diagnostic cases must stay in dev")
    if final and pending:
        errors.append("Unreviewed references or missing UC links")
    return {
        "cases": count,
        "versions": sum(len(c["expected_versions"]) for c in cases),
        "three_batch_cases": sum(len(c["expected_versions"]) >= 3 for c in cases),
        "multi_batch_cases": multi,
        "edge_cases": edge,
        "case_types": dict(Counter(c["case_type"] for c in cases)),
        "splits": dict(Counter(c["split"] for c in cases)),
        "uc_coverage": dict(sorted(uc_counts.items())),
        "uc_by_split": split_coverage,
        "source_types": dict(Counter(c["source_type"] for c in cases)),
        "missing_uc": [c["id"] for c in cases if not c.get("uc_refs")],
        "pending_review_or_uc": pending,
        "errors": errors,
        "valid": not errors,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--final", action="store_true", help="Require approved references and UC links")
    args = parser.parse_args()
    report = check(final=args.final)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    raise SystemExit(0 if report["valid"] else 1)
