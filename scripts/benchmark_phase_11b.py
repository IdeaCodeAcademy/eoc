"""Measure a local directional comparison against the exact approved Community samples."""

import argparse
import gc
import hashlib
import json
import platform
import statistics
import sys
import time
import tracemalloc
import zipfile
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from eoc.migration import analyze_pair, comparison
from eoc.migration_graph import dependencies
from eoc.migration_plan import plan, risks
from eoc.migration_report import render
from eoc.migration_snapshot import _samples, capture, validate
from eoc.rules import safe_path
from eoc.versions import profile

MODULES = ["purchase", "sale", "stock", "account", "mrp", "hr", "project"]
OPTIONS = {"modules": MODULES}
CONFIG = {"name": "benchmark", "source": {"version": "16.0", "edition": "community", "core_path": "16.0"},
          "target": {"version": "20.0", "edition": "community", "core_path": "20.0"}, "options": OPTIONS}


def _prepare(local, sources):
    samples = _samples()
    receipt = {}
    for version in ("16.0", "20.0"):
        sample = samples[version]
        if sample["revision"] != profile(version)["revision"]:
            raise ValueError("The benchmark version and source inventory disagree.")
        total = 0
        for relative, expected in sample["files"].items():
            path = safe_path(sources, f"{version}/{relative}")
            if not path.is_file() or path.stat().st_size > 8 * 1024 * 1024:
                raise ValueError("Expected regular reviewed source files.")
            raw = path.read_bytes()
            if hashlib.sha256(raw).hexdigest() != expected:
                raise ValueError(f"Sample does not match {version} at {relative}.")
            dest = local / version / relative
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(raw)
            total += len(raw)
        receipt[version] = {"files": len(sample["files"]), "bytes": total, "revision": sample["revision"]}
    validate(local, CONFIG)
    return receipt


def _wheel_stats(wheel):
    if not wheel:
        return {"status": "NOT RUN", "reason": "No wheel supplied."}
    with zipfile.ZipFile(wheel) as archive:
        files = [row for row in archive.infolist() if row.filename.startswith("eoc/") and not row.is_dir()]
        if not files or archive.testzip():
            raise ValueError("Expected a reviewed EOC wheel.")
        members = {member.filename for member in files}
        for path in (ROOT / "eoc").glob("migration*.py"):
            member = path.relative_to(ROOT).as_posix()
            if member not in members or archive.read(member) != path.read_bytes():
                raise ValueError("The wheel contains different migration code.")
        return {"status": "OBSERVED", "bytes": wheel.stat().st_size, "sha256": hashlib.sha256(wheel.read_bytes()).hexdigest(),
                "package_payload_bytes": sum(item.file_size for item in files)}


def benchmark(sources, repeat, wheel=None):
    if not 1 <= repeat <= 20:
        raise ValueError("Select between one and twenty warm samples.")
    timings = {}

    def measure(label, callback):
        samples = []
        for _ in range(repeat + 1):
            gc.collect()
            start = time.perf_counter_ns()
            result = callback()
            samples.append(round((time.perf_counter_ns() - start) / 1e6, 4))
        timings[label] = {"first_ms": samples[0], "warm_median_ms": statistics.median(samples[1:]),
                          "warm_ms": samples[1:]}
        return result

    with TemporaryDirectory() as temp:
        root = Path(temp).resolve()
        files = _prepare(root, sources)
        source, target = measure("snapshot_pair", lambda: [capture(root, CONFIG, side, refresh=True)
                                                          for side in ("source", "target")])
        for endpoint in (source, target):
            receipt = files[endpoint["version"]]
            if endpoint["revision"] != receipt["revision"]:
                raise ValueError("Snapshot did not bind to the reviewed revision.")
            receipt.update(declarations=len(endpoint["rows"]), modules=sorted(endpoint["modules"]))
        storage = {"indexes": sum(p.stat().st_size for p in root.rglob("*.sqlite3")),
                   "snapshots": sum(p.stat().st_size for p in (root / ".eoc").rglob("*.json"))}
        if not all(storage.values()):
            raise ValueError("Expected private indexes and immutable snapshots.")
        measure("cached_pair", lambda: [capture(root, CONFIG, side, write=False) for side in ("source", "target")])
        results = {}
        for label, query in (
            ("module", {"module": "purchase"}),
            ("model", {"kind": "model", "model": "purchase.order"}),
            ("field", {"kind": "field", "model": "purchase.order", "name": "amount_total"}),
            ("method", {"kind": "method", "model": "purchase.order", "name": "button_confirm"}),
            ("selected_scope", {}),
        ):
            matches = measure(label, lambda query=query: comparison(source, target, **query))
            results[label] = {"filter": query, "rows": len(matches)}
        graph = measure("dependencies", lambda: dependencies(source, target, OPTIONS))
        data = measure("analysis", lambda: analyze_pair(source, target, CONFIG))
        items = measure("risk", lambda: risks(source, target, data["differences"], graph, data["replacements"],
                                               data["mappings"], OPTIONS))
        measure("plan", lambda: plan(graph, items, data["estimate"]))
        outputs = {}
        for kind in ("technical", "management"):
            report = measure(f"html_{kind}", lambda kind=kind: render(data, "html", kind))
            outputs[kind] = len(report.encode("utf-8"))
    # Keep the allocation probe separate from elapsed-time measurements.
    with TemporaryDirectory() as temp:
        root = Path(temp).resolve()
        _prepare(root, sources)
        gc.collect()
        tracemalloc.start()
        try:
            before = capture(root, CONFIG, "source", refresh=True)
            after = capture(root, CONFIG, "target", refresh=True)
            report = render(analyze_pair(before, after, CONFIG), "html", "technical")
            _, peak = tracemalloc.get_traced_memory()
        finally:
            tracemalloc.stop()
    return {"system": platform.system(), "architecture": platform.machine(), "python": platform.python_version(),
            "iterations": repeat, "scope": "Static exact sampled files, Community 16.0 to 20.0. No runtime.",
            "sources": files, "roots": MODULES, "matches": results, "timings": timings,
            "storage_bytes": storage, "html_bytes": outputs, "peak_python_bytes": peak,
            "wheel": _wheel_stats(wheel)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sources", type=Path, required=True, help="Parent of reviewed 16.0 and 20.0 snapshots")
    parser.add_argument("--repeat", type=int, default=3)
    parser.add_argument("--wheel", type=Path, help="Local reviewed wheel built from this checkout")
    args = parser.parse_args()
    print(json.dumps(benchmark(args.sources.resolve(strict=True), args.repeat, args.wheel), indent=2))


if __name__ == "__main__":
    main()

