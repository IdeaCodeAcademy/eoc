"""Join reviewed local platform receipts to a project's isolated Odoo results."""

import argparse
import hashlib
import json
import sys
from pathlib import Path

if not sys.flags.isolated:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def platform_rows(receipts, wheel):
    from eoc.distribution import VERSION

    with wheel.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    rows = {}
    required = {"current_startup", "current_init", "current_doctor", "discovery", "skill", "agent",
                "context", "scan", "memory_recall", "workflow", "repair", "uninstall"}
    for path in receipts:
        if path.is_symlink() or not path.is_file() or path.stat().st_size > 100_000:
            raise ValueError("Expected a regular, bounded platform receipt.")
        item = json.loads(path.read_bytes())
        if item["current"] != VERSION or item["wheel_sha256"] != digest:
            raise ValueError("Platform results refer to a different build.")
        system = item["system"]
        cpu = item["architecture"]
        name = ("macOS" if system == "Darwin" else system) + " · " + cpu
        if name in rows or item["status"] != "PASS" or not required <= item["ms"].keys():
            raise ValueError("Incomplete or duplicate platform result.")
        if any(type(n) not in (int, float) or n < 0 for n in item["ms"].values()):
            raise ValueError("Invalid platform measurement.")
        full = all(item[key] == "PASS" for key in ("repair", "uninstall", "update", "rollback",
                                                   "memory_source_workflow", "mcp_stdio"))
        full &= item.get("previous") == "0.2.0a3" and {"update", "mcp_stdio", "rollback"} <= item["ms"].keys()
        if system == "Linux":
            full &= item.get("cleanup") == "PASS" and item.get("network") == "none" and bool(item.get("execution"))
        if not item["project_files_preserved"]:
            raise ValueError("Empty platform preservation check.")
        rows[name] = {"name": name, "mode": item.get("execution", "Local platform probe"),
                      "status": "PASS" if full else "PARTIAL", "evidence": item}
    for name in ("macOS · arm64", "macOS · x86_64", "Linux · aarch64", "Linux · x86_64", "Windows · AMD64", "WSL2"):
        rows.setdefault(name, {"name": name, "status": "NOT_RUN", "mode": "Unavailable",
                               "reason": "No independent local platform receipt supplied."})
    return list(rows.values())


def main():
    from eoc.runtime_cli import report
    from eoc.runtime_environment import history
    from eoc.runtime_report import render

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", type=Path, required=True)
    parser.add_argument("--wheel", type=Path, required=True)
    parser.add_argument("--platform", action="append", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True, help="A new private directory")
    args = parser.parse_args()
    data = report(history(args.project.resolve(strict=True)), platform_rows(args.platform, args.wheel))
    args.output.mkdir(mode=0o700, exist_ok=False)
    for ext, fmt in (("json", "json"), ("html", "html"), ("csv", "csv"), ("md", "markdown")):
        (args.output / ("compatibility." + ext)).write_text(render(data, fmt), encoding="utf-8")


if __name__ == "__main__":
    main()
