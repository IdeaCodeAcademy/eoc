"""Compare two trusted local EOC wheels on the same isolated, synthetic projects."""

import argparse
import hashlib
import io
import json
import os
import platform
import statistics
import subprocess
import sys
import tempfile
import tracemalloc
from contextlib import redirect_stdout
from pathlib import Path
from time import perf_counter_ns

PROMPT = "Create a company-specific asset register with access control and lifecycle validation."
SERIES = ("20.0", "19.0", "18.0", "17.0", "16.0")
TARGET = ("--version", "20.0", "--edition", "community")
CASES = {
    "source_detect": ("source", "detect"),
    "rules": ("rules", "select", "--task", "backend", *TARGET),
    "knowledge": ("knowledge", "search", PROMPT, *TARGET),
    "skills": ("skills", "select", PROMPT, "--task", "backend", *TARGET),
    "context": ("context", "build", "--task", "backend", "--query", PROMPT, *TARGET,
                "--include-source", "--include-skills", "--skill", "odoo-access-rights",
                "--include-memory", "--budget", "8000"),
    "index_switch": ("source", "status"),
    "versions_detect": ("versions", "detect"),
    "fact_lookup": ("compatibility", "explain", "security.access.19"),
    "detect_api": (),
    "fact_api": (),
}
NEW = {"versions_detect", "fact_lookup", "detect_api", "fact_api"}


def require(condition, description):
    if not condition:
        raise RuntimeError(description)


def invoke(*args):
    from eoc.__main__ import main

    with redirect_stdout(io.StringIO()) as output:
        code = main([*args, "--json"])
    result = json.loads(output.getvalue())
    require(code == 0 and result, f"Unexpected result in {args[0]} {args[1]}")
    return result


def setup():
    for version in SERIES:
        project = Path.cwd() / version
        addon = project / "custom-addons" / "demo_register"
        addon.mkdir(parents=True)
        (addon / "__manifest__.py").write_text(repr({
            "name": "Demo register", "version": version + ".1.0.0", "depends": ["base"],
        }), encoding="utf-8")
        (addon / "models.py").write_text(
            "from odoo import fields, models\n"
            "class Asset(models.Model):\n"
            "    _name = 'demo.asset'\n"
            "    company_id = fields.Many2one('res.company', required=True)\n", encoding="utf-8")
        invoke("init", "--project", str(project), "--custom-addons", "custom-addons",
               "--odoo-version", version, "--edition", "community", "--non-interactive")
        scanned = invoke("source", "scan", "--project", str(project))
        require(scanned["state"] == "CURRENT" and scanned["counts"]["modules"] == 1, "Index setup failed")
        invoke("memory", "init", "--project", str(project))


def operation(case):
    if case == "detect_api":
        from eoc.version_detection import detect

        result = detect(Path.cwd())
        require(result["version"] == "20.0" and result["status"] == "RESOLVED", "Detection failed")
        return {}
    if case == "fact_api":
        from eoc.versions import explain

        require(explain("security.access.19")["id"] == "security.access.19", "Unexpected fact")
        return {}
    if case == "index_switch":
        for version in SERIES:
            result = invoke(*CASES[case], "--project", str(Path.cwd().parent / version))
            require(result["state"] == "CURRENT" and result["counts"]["modules"] == 1, "Invalid index")
        return {"projects": len(SERIES)}
    result = invoke(*CASES[case])
    if case == "versions_detect":
        require(result["version"] == "20.0" and result["status"] == "RESOLVED", "Detection failed")
    elif case == "fact_lookup":
        require(result["id"] == "security.access.19", "Unexpected fact")
    elif case == "rules":
        require(result["selected"], "No applicable rules")
    elif case == "skills":
        require(result.get("primary") or result.get("clarification"), "No selection outcome")
        return {"primary": result.get("primary"), "clarification": bool(result.get("clarification"))}
    elif case == "context":
        require(result["status"] == "OK" and result["estimated_units"] <= 8000, "Context budget exceeded")
        require(result["source_evidence"], "Missing scoped evidence")
        return {"estimated_units": result["estimated_units"], "budget": 8000}
    return {}


def worker(case, repeats):
    if case == "prepare":
        setup()
        return {"projects": len(SERIES)}
    if case == "heap":
        tracemalloc.start()
        for _ in range(repeats):
            operation("index_switch")
            for version in SERIES:
                stats = invoke("memory", "stats", "--project", str(Path.cwd().parent / version))
                require(stats["total"] == 0, "Unexpected memory content")
        current, peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        return {"peak_heap_bytes": peak, "end_heap_bytes": current, "rounds": repeats}
    elapsed = []
    for _ in range(repeats + 1):
        start = perf_counter_ns()
        detail = operation(case)
        elapsed.append(round((perf_counter_ns() - start) / 1_000_000, 4))
    return {"cold_ms": elapsed[0], "warm_median_ms": round(statistics.median(elapsed[1:]), 4),
            "warm_ms": elapsed[1:], **detail}


def run(wheel, root, repeats, *, baseline):
    root.mkdir()
    env = {"HOME": str(root), "PATH": os.defpath, "PIP_CONFIG_FILE": os.devnull, "PIP_NO_INDEX": "1",
           "PYTHONNOUSERSITE": "1"}
    prefix = root / "application"
    python = prefix / "bin/python"

    def command(cmd, cwd):
        return subprocess.check_output(cmd, env=env, cwd=cwd, timeout=180, text=True)

    command([Path(sys._base_executable).resolve(), "-I", "-B", "-m", "venv", "--copies", prefix], root)
    command([python, "-I", "-B", "-m", "pip", "install", "--no-deps", "--no-compile", "--no-index",
             "--no-cache-dir", wheel.resolve(strict=True)], root)
    package, = prefix.glob("lib/python*/site-packages/eoc")
    result = {"wheel_bytes": wheel.stat().st_size, "wheel_sha256": hashlib.sha256(wheel.read_bytes()).hexdigest(),
              "installed_eoc_bytes": sum(p.stat().st_size for p in package.rglob("*") if p.is_file()),
              "timings": {}}
    for case in ("prepare", *CASES, "heap"):
        if baseline and case in NEW:
            result["timings"][case] = {"status": "NOT RUN", "reason": "Absent from Phase 10"}
            continue
        data = json.loads(command([python, "-I", "-B", Path(__file__).resolve(), "--worker", case,
                                   "--repeat", str(repeats)], root if case == "prepare" else root / SERIES[0]))
        if case in CASES:
            result["timings"][case] = data
        else:
            result[case] = data
    return result


def benchmark(baseline, wheel, repeats):
    with tempfile.TemporaryDirectory() as name:
        home = Path(name).resolve()
        previous = run(baseline, home / "previous", repeats, baseline=True)
        current = run(wheel, home / "current", repeats, baseline=False)
    delta = {key: current[key] - previous[key] for key in ("wheel_bytes", "installed_eoc_bytes")}
    return {"python": platform.python_version(), "architecture": platform.machine(),
            "system": platform.system(), "os_version": platform.mac_ver()[0] or platform.release(),
            "series": SERIES, "prompt": PROMPT, "warm_repeats": repeats, "operations": CASES,
            "scope": "Local wheel, synthetic Community projects, no runtime. Cold includes EOC imports in a fresh "
                     "process. Warm repeats use the same process. Each switch visits five existing indexes.",
            "phase_10": previous, "phase_11a": current, "size_delta": delta}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline-wheel", type=Path)
    parser.add_argument("--wheel", type=Path)
    parser.add_argument("--repeat", default=5, type=int)
    parser.add_argument("--worker", choices=(*CASES, "prepare", "heap"), help=argparse.SUPPRESS)
    args = parser.parse_args()
    if not 1 <= args.repeat <= 100:
        parser.error("Select between 1 and 100 warm repetitions.")
    if args.worker:
        print(json.dumps(worker(args.worker, args.repeat)))
    else:
        if not args.baseline_wheel or not args.wheel:
            parser.error("Supply both trusted local wheel paths.")
        print(json.dumps(benchmark(args.baseline_wheel, args.wheel, args.repeat), indent=2))


if __name__ == "__main__":
    main()
