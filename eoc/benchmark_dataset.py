"""Read the operator's frozen public cases separately from the private contracts."""

import hashlib
import json
import re
from collections import Counter
from copy import deepcopy
from functools import lru_cache
from itertools import combinations
from pathlib import Path

from .benchmark_experiment import digest
from .benchmark_grading import validate_rubric
from .benchmark_isolation import fingerprint as snapshot_hash
from .benchmark_isolation import safe_name
from .benchmark_metrics import default_budgets
from .distribution import resource_root
from .runtime_environment import registry

VERSION = "1.0.1"
FROZEN = "c16e38339d6637413dbe9f06d4a9265659998eb3f3a003cbff435d5551a81564"
CATEGORIES = {"module": 12, "backend": 12, "frontend": 8, "discovery": 10, "bugfix": 10, "security": 8,
              "multi_company": 6, "performance": 6, "migration": 8, "reporting": 5, "integration": 5,
              "testing": 5, "business": 5}
SPLITS = {"development": 20, "validation": 20, "held-out": 60}
DIFFICULTY = {"easy": 25, "medium": 40, "hard": 25, "expert": 10}
VERSIONS = {"20.0": 40, "19.0": 20, "18.0": 15, "17.0": 10, "16.0": 15}
PUBLIC = tuple(f"datasets/{split}.json" for split in SPLITS)
PRIVATE = "grading/contracts.json"
FIXTURES = "fixtures/snapshots.json"
SCHEMA = "schemas/task.json"


def _require(value, reason):
    if not value:
        raise ValueError(reason)


@lru_cache(maxsize=10)
def _parse(data):
    return json.loads(data)


def _read(root, name, expected=FROZEN):
    folder = (Path(root) if root else resource_root() / "benchmarks").resolve(strict=True)
    path = folder / safe_name(name) if name != PRIVATE else folder / PRIVATE
    _require(path.resolve(strict=True) == path and path.is_file() and path.stat().st_size <= 4_000_000,
             "Invalid benchmark input.")
    data = path.read_bytes()
    _require(hashlib.sha256(data).hexdigest() == expected, f"Frozen benchmark mismatch in {name}.")
    return _parse(data)


def _item(root, member, task):
    index = _read(root, "registry.yaml")
    key = task["id"]
    _require(key in index["tasks"] and digest(task) == index["tasks"][key]["task"], "Task identity changed.")
    return _read(root, member, index["files"][member])[key]


def contract(task, root=None):
    """Privileged operator call. Never attach this result to a participant workspace."""
    return deepcopy(_item(root, PRIVATE, task))


def starter_files(task, root=None):
    """Read a single allowlisted participant snapshot without loading any grading resources."""
    files = _item(root, FIXTURES, task)
    result = {str(safe_name(name)): body.encode() for name, body in files.items()}
    _require(result and snapshot_hash(result) == task["snapshot"], "Starter snapshot mismatch.")
    return result


def load(root=None):
    """Load participant-visible fields only. Never expose the full pool during a trial."""
    index = _read(root, "registry.yaml")
    rows = []
    for split, member in zip(SPLITS, PUBLIC, strict=True):
        batch = _read(root, member, index["files"][member])
        _require(all(task["split"] == split for task in batch), "Task in the wrong split.")
        rows.extend(batch)
    return deepcopy(sorted(rows, key=lambda item: item["id"]))


def _schema(value, spec):
    """Apply the constrained JSON Schema vocabulary used by the pinned task schema."""
    kind = {"object": dict, "array": list, "string": str, "integer": int}[spec["type"]]
    _require(type(value) is kind, "Wrong field type.")
    if kind is dict:
        _require(set(spec["required"]) <= value.keys() <= spec["properties"].keys(), "Invalid task fields.")
        for key, item in value.items():
            _schema(item, spec["properties"][key])
    elif kind is list:
        _require(len(value) >= spec["minItems"] and all(type(x) is str for x in value)
                 and len(set(value)) == len(value), "Expected distinct entries.")
        for item in value:
            _schema(item, spec["items"])
    elif kind is int:
        _require(value >= spec["minimum"], "Invalid budget.")
    else:
        _require(value.strip() and len(value) >= spec.get("minLength", 1)
                 and ("enum" not in spec or value in spec["enum"])
                 and ("pattern" not in spec or re.fullmatch(spec["pattern"], value)), "Invalid task value.")


def validate_task(task, root=None):
    index = _read(root, "registry.yaml")
    _schema(task, _read(root, SCHEMA, index["files"][SCHEMA]))
    _require(task["budget"] == default_budgets()[task["difficulty"]], "Wrong default budget.")
    _require((task["language"] == "my") == ("requirement_en" in task)
             and (task["language"] == "my") == bool(re.search("[\u1000-\u109f]", task["requirement"])),
             "Wrong task language.")
    src = task["source"]
    _require(("origin" in src) == (task["category"] == "migration"), "Invalid migration endpoints.")
    pins = registry()
    for row in (src, src["origin"]) if "origin" in src else (src,):
        v = row.get("version", task["version"])
        _require(row["revision"] == pins[v]["revision"] and (row is src or v != task["version"]),
                 "Community revision mismatch.")
        for name in row["files"]:
            _require(safe_name(name).parts[0] in ("odoo", "addons"), "Source outside the public tree.")
    if task["split"] != "development":
        _require(not task["family"].startswith("calibration-"), "Demonstration in evaluation data.")
    if task["split"] == "held-out":
        brief = task.get("requirement_en", task["requirement"])
        _require(not re.search(r"asset register|training register|purchase approval|5,000,000", brief, re.IGNORECASE),
                 "Demonstration in held-out data.")
    return True


def duplicate_review(rows):
    """Reject shared family labels across splits and near-identical public briefs."""
    normalized = {}
    families = {}
    for task in rows:
        key = task["id"]
        family = task["family"]
        split = task["split"]
        _require(families.setdefault(family, split) == split, "Cross-split family leakage.")
        _require(key not in normalized, "Duplicate task ID.")
        text = task.get("requirement_en", task["requirement"]).casefold()
        terms = re.findall(r"[a-z]{3,}", text)
        _require(terms, "Expected an English comparison brief.")
        normalized[key] = set(terms)
    peak = 0
    for a, b in combinations(normalized.values(), 2):
        ratio = len(a & b) / len(a | b)
        peak = max(peak, ratio)
        _require(ratio < 0.65, "Duplicate or near-duplicate briefs.")
    for k in ("title", "snapshot"):
        _require(len({t[k].casefold() for t in rows}) == len(rows), "Repeated title or snapshot.")
    return {"pairs": len(rows) * (len(rows) - 1) // 2, "max_jaccard": round(peak, 5), "threshold": 0.65,
            "families": len(families), "cross_split_families": 0, "near_duplicates": 0}


def validate(root=None):
    """Verify the complete operator bundle including per-task hashes and evaluator contracts."""
    index = _read(root, "registry.yaml")
    _require(index["version"] == VERSION and index["categories"] == CATEGORIES
             and set(index["files"]) == {*PUBLIC, SCHEMA, FIXTURES, PRIVATE}, "Unexpected dataset inventory.")
    rows = load(root)
    inventory = set(index["tasks"])
    _require(inventory == {f"OD-{i:03d}" for i in range(1, 101)}, "Dataset IDs changed.")
    for member in (FIXTURES, PRIVATE):
        _require(set(_read(root, member, index["files"][member])) == inventory, "Mismatched artifact IDs.")
    counts = {}
    for field, target in (("split", SPLITS), ("category", CATEGORIES), ("difficulty", DIFFICULTY),
                          ("version", VERSIONS)):
        counts[field] = dict(Counter(t[field] for t in rows))
        _require(counts[field] == target, "Wrong distribution for " + field)
    for split, total in SPLITS.items():
        part = [t for t in rows if t["split"] == split]
        _require({t["category"] for t in part} == set(CATEGORIES), "Missing category in split.")
        for key, targets in (("version", VERSIONS), ("difficulty", DIFFICULTY)):
            _require(Counter(t[key] for t in part) == {k: n * total // 100 for k, n in targets.items()},
                     "Split stratification mismatch.")
    review = duplicate_review(rows)
    challenges = set()
    for task in rows:
        validate_task(task, root)
        manifest = index["tasks"][task["id"]]
        _require(digest(task) == manifest["task"] and snapshot_hash(starter_files(task, root)) == manifest["snapshot"],
                 "Task or snapshot mismatch.")
        rubric = contract(task, root)
        validate_rubric(task, rubric)
        _require(digest(rubric) == manifest["contract"] and rubric["challenge"] not in challenges,
                 "Invalid or repeated rubric.")
        challenges.add(rubric["challenge"])
    counts["language"] = dict(Counter(t["language"] for t in rows))
    return {"status": "PASS", "version": VERSION, "sha256": FROZEN, "tasks": len(rows),
            "counts": counts, "duplicates": review, "provenance": index["provenance"]}

