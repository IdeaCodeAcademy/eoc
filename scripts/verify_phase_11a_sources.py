"""Check version references against operator-supplied Community and documentation snapshots."""

import argparse
import csv
import hashlib
import io
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from eoc.versions import facts, series, source, validate

LIMIT = 8 * 1024 * 1024


def read_evidence(base, version, name, digest):
    path = base / version / name
    if not path.is_relative_to(base / version) or path.resolve() != path or not path.is_file():
        raise ValueError(f"Missing or redirected evidence for {version} in {name}")
    with path.open("rb") as stream:
        data = stream.read(LIMIT + 1)
    if len(data) > LIMIT or hashlib.sha256(data).hexdigest() != digest:
        raise ValueError(f"Source size or SHA-256 differs for {version} in {name}")
    return data.decode("utf-8")


def check_anchor(fact, text):
    """Inspect exact line positions and selected structural observations without importing Odoo."""
    lines = text.splitlines()
    if not 1 <= fact["line"] <= len(lines):
        return False
    line = lines[fact["line"] - 1]
    key, value = fact["subject"], fact["value"]
    if key == "security.access":
        return next(csv.reader(io.StringIO(text))) == value["headers"] and fact["path"].endswith("/" + value["file"])
    if key == "views.list":
        return f"('{value}'," in line
    if key == "views.modifiers":
        return ("node.attrib.pop('attrs'" if value == "attrs" else "//*[@attrs]") in line
    if key == "javascript.patch":
        return ("patch(obj, patchName," if value == "named" else "patch(objToPatch, extension)") in line
    if key == "controllers.json":
        return "/web/dataset/call_kw" in line and f"type='{value}'" in line
    if key == "integration.dataset":
        return "/web/dataset/call_kw" in line and f'auth="{value}"' in line
    if key in {"orm.search_fetch", "orm.check_access_rights", "testing.savepoint"}:
        kind = "class" if key == "testing.savepoint" else "def"
        pattern = rf"^\s*{kind}\s+{re.escape(fact['symbol'])}\("
        return bool(re.search(pattern, text, flags=re.MULTILINE)) is value
    if fact["category"] == "orm":
        return f"def {fact['symbol']}(" in line
    return bool(line.strip())


def verify(sources, documentation, versions):
    validate()
    checks = {}
    for version in versions:
        origin = source(version)
        texts = {path: read_evidence(sources, version, path, digest) for path, digest in origin["files"].items()}
        rows = facts(version)
        for row in rows:
            if not check_anchor(row, texts[row["path"]]):
                raise ValueError(f"Check source position or declaration for {row['id']}")
        docs = origin.get("documentation_hashes", {})
        if documentation:
            for path, digest in docs.items():
                read_evidence(documentation, version, path, digest)
        checks[version] = {"revision": origin["revision"], "files": len(texts), "positions": len(rows),
                           "documentation_files": len(docs) if documentation else "NOT RUN"}
    return {"status": "PASS", "runtime": "NOT RUN", "scope": "File digests, positions and selected declarations",
            "checks": checks}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sources", required=True, type=Path, help="parent of series-named Community snapshots")
    parser.add_argument("--documentation", type=Path, help="parent of matching documentation trees")
    parser.add_argument("--version", action="append", choices=series(), help="repeat for multiple series")
    args = parser.parse_args()
    try:
        report = verify(args.sources.resolve(), args.documentation and args.documentation.resolve(),
                        args.version or series())
    except (OSError, ValueError, KeyError, TypeError) as error:
        reason = str(error) if type(error) is ValueError else "Check the catalog and local snapshot permissions."
        print(json.dumps({"status": "FAIL", "reason": reason}))
        return 1
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
