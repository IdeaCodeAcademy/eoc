"""Offline runtime evidence scenarios and optional source-coverage replay on the same 11B cohort."""

import argparse
import hashlib
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from eoc.migration_diff import compare
from eoc.migration_snapshot import _samples, capture, digest, require
from eoc.runtime_reconcile import DIRECTIONS, coverage, reconcile, stable_id
from eoc.versions import profile
from scripts.verify_migration_samples import reproduce

RECEIPT = ROOT / "evaluations/phase-11c-coverage.json"
BASELINE = ROOT / "evaluations/phase-11b-community.json"
REASONS = ("MISSING_SOURCE_COVERAGE", "MISSING_TARGET_COVERAGE", "DYNAMIC_DECLARATION", "UNRESOLVED_INHERITANCE",
           "MISSING_ENTERPRISE_EVIDENCE", "AMBIGUOUS_RENAME", "MISSING_RUNTIME_EVIDENCE", "UNSUPPORTED_PARSER", "OTHER")


def _evidence(ref):
    return [ref["path"], ref["line_start"], ref["fingerprint"]]


def _name(row):
    owner = row["model"] if row["declaration"] in {"field", "method", "constraint"} else None
    return row["module"], row["declaration"], owner, row["name"]


def _changes(row, side):
    return {k: v[side] for k, v in row["changes"].items()}


def _anchor(row, side):
    # Weak or non-unique matches merit review only. Group identity stays local to an addon.
    attrs = _changes(row, side)
    kind = row["declaration"]
    if kind == "access":
        detail = (attrs.get("model_hint") or row.get("model"), attrs.get("group"), attrs.get("operations"))
        if all(detail):
            return row["module"], kind, digest(detail)
    if kind == "method" and attrs.get("nontrivial") and attrs.get("body"):
        return row["module"], kind, row.get("model"), attrs["body"]
    if kind == "field" and (attrs.get("compute") or attrs.get("related")):
        return row["module"], kind, row.get("model"), digest([attrs.get("compute"), attrs.get("related")])
    return None


def _reason(row, side, opposite):
    traits = _changes(row, side)
    if row[side].get("origin") == "enterprise":
        return "MISSING_ENTERPRISE_EVIDENCE"
    if traits.get("dynamic") or traits.get("dynamic_keywords"):
        return "DYNAMIC_DECLARATION"
    if traits.get("parent") or traits.get("inherits") or traits.get("delegates"):
        return "UNRESOLVED_INHERITANCE"
    if (key := _anchor(row, side)) and key in opposite:
        return "AMBIGUOUS_RENAME"
    if row[side].get("confidence") in ("unresolved", "heuristic"):
        return "UNSUPPORTED_PARSER"
    return "MISSING_TARGET_COVERAGE" if side == "before" else "MISSING_SOURCE_COVERAGE"


def _expanded(parent, extra, version, approved, work):
    expected = {**_samples()[version]["files"], **approved}
    for name, sha in expected.items():
        root = (extra if name in approved else parent) / version
        path = root / name
        require(path.is_relative_to(root) and path.resolve() == path and path.is_file(), "Unsafe reviewed file path.")
        require(path.stat().st_size <= 5_000_000, "Unexpected sample size.")
        body = path.read_bytes()
        require(hashlib.sha256(body).hexdigest() == sha, "Expanded file digest mismatch.")
        out = work / version / name
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(body)
    snap = capture(work, {"name": "recheck", "source": {"version": version, "edition": "community",
                                                        "core_path": version}}, "source")
    require(snap["files"]["community_0"] == expected and snap["detected"] == version, "Expanded inventory mismatch.")
    return snap


def _measure(src, dst, a, b, baseline, expanded, roots):
    pins = a["revision"], b["revision"]
    rows = [r for r in compare(a, b) if r["module"] in roots]
    require(Counter(r["status"] for r in rows) == baseline["scope_counts"], "Prior comparison changed.")
    old = [r for r in rows if r["status"] == "UNVERIFIED"]
    new = [r for r in compare(expanded[src], expanded[dst]) if r["module"] in roots]
    pairs = defaultdict(list)
    anchors = {"before": set(), "after": set()}
    for row in new:
        pairs[_name(row)].append(row)
    for row in old:
        side = "before" if row["before"] else "after"
        if key := _anchor(row, side):
            anchors[side].add(key)
    counters = Counter()
    ledger = []
    for row in old:
        side, other = ("before", "after") if row["before"] else ("after", "before")
        anchor = _evidence(row[side])
        symbol = _name(row)
        occurrence = (symbol, side, *anchor)
        identifier = stable_id(*pins, row, counters[occurrence])
        counters[occurrence] += 1
        entry = {"id": identifier, "side": side, "symbol": list(symbol), "original": anchor, "after": "UNVERIFIED",
                 "cause": _reason(row, side, anchors[other])}
        candidates = pairs[symbol]
        # Do not let sort order, a candidate name or another occurrence replace the observed symbol.
        if len(candidates) == 1:
            pair = candidates[0]
            if (pair["status"] in {"UNCHANGED", "MODIFIED"} and pair[side] and pair[other]
                    and _evidence(pair[side]) == anchor and row["declaration"] != "asset"):
                entry.update(after=pair["status"], counterpart=_evidence(pair[other]), changed=sorted(pair["changes"]))
        ledger.append(entry)
    ledger.sort(key=lambda item: item["id"])
    require(len({item["id"] for item in ledger}) == len(old), "Duplicate cohort identifier.")
    resolved = [r for r in ledger if r["after"] != "UNVERIFIED"]
    causes = Counter(r["cause"] for r in ledger if r["after"] == "UNVERIFIED")
    summary = {"source": src, "target": dst, "before": len(old), "after": len(old) - len(resolved),
               "purchase_review": baseline["examples"]["method"],
               "resolved": len(resolved), "paired": dict(Counter(r["after"] for r in resolved)),
               "causes": {reason: causes[reason] for reason in REASONS},
               "observed_side_before": dict(Counter(row["side"] for row in ledger)),
               "pair_ids_sha256": digest([item["id"] for item in ledger]),
               "expanded_all_unverified": sum(r["status"] == "UNVERIFIED" for r in new),
               "examples": resolved[:3], "unresolved_examples": [r for r in ledger if r["after"] == "UNVERIFIED"][:2]}
    return summary, ledger


def _bytes(data):
    return (json.dumps(data, sort_keys=True, separators=(",", ":")) + "\n").encode()


def replay(parent, extra, ledger_path):
    prior = json.loads(BASELINE.read_bytes())
    baseline = {(r["source"], r["target"]): r for r in prior["comparisons"]}
    reviewed = json.loads(RECEIPT.read_bytes())["extra_files"]
    results, ledger = [], {}
    with TemporaryDirectory() as tmp:
        work = Path(tmp).resolve()
        regenerated, symbols = reproduce(parent, work)
        require(digest(regenerated["samples"]) == digest(_samples()), "Reference comparison data changed.")
        inventory = json.dumps(symbols, sort_keys=True, separators=(",", ":")).encode()
        require(hashlib.sha256(inventory).hexdigest() == prior["inventory"]["sha256"], "Historical inventory mismatch.")
        expanded = {v: _expanded(parent, extra, v, records, work) for v, records in reviewed.items()}
        for src, dst, total in DIRECTIONS:
            a, b = (json.loads((work / f"{v}.json").read_bytes()) for v in (src, dst))
            result, records = _measure(src, dst, a, b, baseline[src, dst], expanded, prior["roots"])
            require(len(records) == total, "The evaluated population changed.")
            results.append(result)
            ledger[f"{src}-to-{dst}"] = records
    serialized = _bytes(ledger)
    if ledger_path:
        with ledger_path.open("xb") as stream:
            stream.write(serialized)
    return {"schema": 1, "status": "PARTIAL", "scope": "Four directed 11B cohorts. Static declaration pairs only.",
            "baseline_inventory_sha256": prior["inventory"]["sha256"], "extra_files": reviewed,
            "revisions": {v: r["revision"] for v, r in prior["versions"].items()},
            "reproduced_files": sum(len(item["files"]) for item in symbols.values()),
            "additional_files": sum(map(len, reviewed.values())), "ledger_sha256": hashlib.sha256(serialized).hexdigest(),
            "directions": results, "runtime_resolutions": 0,
            "limitations": ["No record was removed from the historical cohort. Expanded totals include new cases.",
                            "Single-sided declarations remain uncertain. Paired declarations do not prove behavior."]}


def evaluate():
    version = "20.0"
    rev = profile(version)["revision"]
    registry = json.loads((ROOT / "versions/runtime.json").read_bytes())["community"]
    image = "sha256:" + "0" * 64
    base = {"id": "fixture", "version": version, "edition": "community", "revision": rev, "image_id": image,
            "identity": {"version": version, "digest": registry[version]["references"]["odoo/release.py"],
                         "odoo": {"id": image}}}
    observe = {"status": "PASS", "observations": {"views.list": "list", "views.action": "list,form"}}
    record = {**base, "stages": {"seed": observe, "upgrade": observe}}

    def result(data, key="views.list.20"):
        return next(r for r in reconcile([data])["findings"] if r["id"] == key)["status"]

    private = {**record, "edition": "enterprise"}
    paired = coverage()["directions"]
    mismatch = {**observe, "observations": {"views.list": "tree"}}
    checks = {
        "unexecuted": reconcile([])["status"] == "NOT_RUN",
        "exact_pin": result(record) == "CONFIRMED",
        "missing_pin": result({**record, "revision": None}) == "UNRESOLVED",
        "different_pin": result({**record, "revision": "f" * 40}) == "UNRESOLVED",
        "missing_runtime_proof": result({**record, "identity": {}}) == "UNRESOLVED",
        "wrong_image": result({**record, "image_id": "sha256:" + "a" * 64}) == "UNRESOLVED",
        "contradiction": result({**base, "stages": {"upgrade": mismatch}}) == "CONTRADICTED",
        "unsupported_series": result({**base, "version": "99.0"}, "scope") == "NOT_APPLICABLE",
        "different_scope": result(record, "views.action.20") == "PARTIALLY_CONFIRMED",
        "one_observation": result({**base, "stages": {"seed": observe}}) == "PARTIALLY_CONFIRMED",
        "no_implicit_confirmation": result(base) == "UNRESOLVED",
        "edition_missing": result(private, "scope") == "UNRESOLVED",
        "edition_cannot_borrow": not any(r["pin_matched"] for r in reconcile([private])["findings"]),
        "edition_isolation": reconcile([private, record])["counts"]["CONFIRMED"] == 1,
        "stable_denominator": sum(r["after"] + r["resolved"] for r in paired) == 7138,
    }
    return {"scope": "Synthetic adapter checks plus recorded cohort integrity. No runtime invocation.",
            "status": "PASS" if all(checks.values()) else "FAIL", "scenarios": checks,
            "metrics": {"scenarios_passed": [sum(checks.values()), len(checks)]}}


def verify_package():
    """Portable smoke test using an offline temporary environment, including a path with spaces."""
    import os
    import platform
    import subprocess

    from eoc.distribution import VERSION
    from scripts.build_release import build

    with TemporaryDirectory() as tmp:
        work = Path(tmp).resolve()
        kit = work / "release"
        wheel = kit / build(kit)["wheel"]
        isolated = work / "EOC smoke"
        env = {**os.environ, "PIP_NO_INDEX": "1", "PIP_CONFIG_FILE": os.devnull, "PYTHONNOUSERSITE": "1",
               "PYTHONUTF8": "1"}

        def invoke(*args):
            return subprocess.check_output(args, cwd=work, env=env, timeout=180)

        invoke(sys.executable, "-I", "-B", "-m", "venv", isolated)
        folder = isolated / ("Scripts" if os.name == "nt" else "bin")
        py = folder / ("python.exe" if os.name == "nt" else "python")
        cli = folder / ("eoc.exe" if os.name == "nt" else "eoc")
        invoke(py, "-I", "-B", "-m", "pip", "install", "--no-index", "--no-deps", "--no-cache-dir", wheel)
        require(json.loads(invoke(cli, "version"))["version"] == VERSION, "Installed product version mismatch.")
        require(json.loads(invoke(cli, "doctor", "--offline"))["status"] == "PASS", "Installed doctor failed.")
        require(json.loads(invoke(cli, "compatibility", "coverage")) == coverage(), "Packaged evidence mismatch.")
        dashboard = invoke(cli, "runtime", "report", "--format", "html")
        require(b'<script type="application/json" id="data">' in dashboard and b"{{SCRIPT}}" not in dashboard,
                "Incomplete offline dashboard.")
        return {"status": "PASS", "version": VERSION, "system": platform.system(),
                "architecture": platform.machine(), "python": platform.python_version(), "runtime": "NOT_RUN"}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ci-package", action="store_true", help="install the built wheel in a clean temporary venv")
    parser.add_argument("--sources", type=Path, help="Phase 11B reviewed files grouped under each version")
    parser.add_argument("--extra", type=Path, help="additional reviewed files grouped under each version")
    parser.add_argument("--ledger", type=Path, help="new path for the complete per-observation review")
    args = parser.parse_args()
    if args.ci_package:
        if args.sources or args.extra or args.ledger:
            parser.error("Package and coverage checks have independent inputs.")
        print(json.dumps(verify_package(), sort_keys=True))
        raise SystemExit(0)
    if bool(args.sources) != bool(args.extra) or args.ledger and not args.sources:
        parser.error("Supply both --sources and --extra to replay the coverage ledger.")
    data = replay(args.sources.resolve(), args.extra.resolve(), args.ledger) if args.sources else evaluate()
    print(json.dumps(data, indent=2, sort_keys=True))
    raise SystemExit(1 if data["status"] == "FAIL" else 0)
