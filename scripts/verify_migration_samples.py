"""Reindex only the pre-reviewed Community files and verify compact offline comparison metadata."""

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from eoc.migration_snapshot import _samples, capture, digest, require
from eoc.versions import profile

MODELS = {"purchase.order", "sale.order", "stock.picking", "account.move", "mrp.production",
          "hr.employee", "project.project", "hr.leave"}
FIELDS = {"amount_total", "company_id", "state", "currency_id", "partner_id", "user_id", "employee_id"}
METHODS = {"button_confirm", "_approval_allowed", "action_confirm", "action_post", "button_validate",
           "action_validate", "action_approve", "create", "write"}


def keep(row):
    kind, name = row["kind"], row["name"]
    return (kind == "module" or kind == "model" and name in MODELS
            or row.get("model") in MODELS and (kind == "field" and name in FIELDS
                                                or kind == "method" and name in METHODS))


def compile_samples(parent, cache):
    samples, inventory = {}, {}
    for version, recorded in sorted(_samples().items()):
        require(recorded["revision"] == profile(version)["revision"], "Unrecognized pin.")
        config = {"name": "community-sample", "source": {"version": version, "edition": "community",
                  "core_path": version, "revision": recorded["revision"]}}
        # The caller supplies a disposable copy of reviewed files. The private index belongs to that copy.
        snap = capture(parent, config, "source")
        files = snap["files"]["community_0"]
        require(files == recorded["files"], "File set mismatch.")
        symbols = defaultdict(list)
        compact = []
        for row in snap["rows"]:
            ev = row["evidence"]
            symbols[ev["path"]].append([row["kind"], row.get("model"), row["name"], ev["line_start"]])
            if not keep(row):
                continue
            item = {k: v for k, v in row.items() if k != "id"}
            item["evidence"] = {k: ev[k] for k in ("origin", "path", "line_start", "line_end", "revision",
                                                      "fingerprint", "symbol", "confidence")}
            compact.append(item)
        samples[version] = {"revision": snap["revision"], "repository": "https://github.com/odoo/odoo",
                            "files": files, "modules": snap["modules"], "parser": snap["parser"], "rows": compact}
        inventory[version] = {"symbols": dict(symbols), "total": len(snap["rows"]), "compact": len(compact),
                              "revision": snap["revision"], "files": files, "coverage": snap["coverage"]}
        if cache:
            (cache / (version + ".json")).write_text(json.dumps(snap))
    return {"schema_version": 1, "samples": samples}, inventory


def reproduce(parent, cache=None):
    import hashlib

    with TemporaryDirectory() as work:
        base = Path(work).resolve()
        for version, sample in _samples().items():
            for name, sha in sample["files"].items():
                path = parent / version / name
                require(path.is_relative_to(parent / version) and path.resolve() == path and path.is_file(),
                        "Invalid snapshot path.")
                data = path.read_bytes()
                require(hashlib.sha256(data).hexdigest() == sha, "Source file digest mismatch.")
                local = base / version / name
                local.parent.mkdir(parents=True, exist_ok=True)
                local.write_bytes(data)
        return compile_samples(base, cache)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sources", type=Path, required=True)
    args = parser.parse_args()
    data, results = reproduce(args.sources.resolve())
    require(digest(data["samples"]) == digest(_samples()), "Extracted references have changed. Review each declaration.")
    print(json.dumps(results, sort_keys=True, separators=(",", ":")))
