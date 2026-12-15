"""Compare a Phase 6.1 asset design to the independently executed reference fixture."""

import argparse
import ast
import csv
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "examples/phase-6-1-asset-register"
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from eoc.security_conventions import verify_security_design


def compare(outputs):
    """Check the static agreement of the design with the exact prior runtime fixture."""
    observed = json.loads((SAMPLE / "runtime-evidence.json").read_text(encoding="utf-8"))
    runtime = observed["runtime"]
    design = verify_security_design(outputs, version=runtime["version"], edition=runtime["edition"],
                                    revision=runtime["revision"])
    if design["status"] != "PASS":
        return design

    fixture = SAMPLE / "eoc_demo_asset_register"
    declaration = design["declaration"]
    file = declaration["file"]
    manifest = ast.literal_eval((fixture / "__manifest__.py").read_text(encoding="utf-8"))
    with (fixture / file).open(newline="", encoding="utf-8") as access:
        reader = csv.DictReader(access)
        rows = list(reader)
        headers = reader.fieldnames
    grants = [row for row in rows if row["group_id/id"]]
    restrictions = [row for row in rows if not row["group_id/id"]]
    expected = {"install", "upgrade"}
    operations = {row["operation"]: row for row in observed["operations"]}
    checks = {
        "pinned_reference_fixture_bytes": all(
            hashlib.sha256((fixture / path).read_bytes()).hexdigest() == data["sha256"]
            for path, data in observed["fixture_files"].items()
        ),
        "base_dependency_and_manifest_load_order": manifest["depends"] == ["base"] and manifest["data"] ==
        ["security/asset_register_groups.xml", file, "views/asset_views.xml"],
        "access_csv_header": headers == declaration["headers"],
        "named_group_grant": len(grants) == 1 and grants[0]["model_id"] == "eoc.demo.asset" and
        grants[0]["operation"] == declaration["grant_operation"] and
        grants[0]["group_id/id"] == "eoc_demo_asset_register.group_asset_register_user",
        "group_less_company_restriction": len(restrictions) == 1 and
        restrictions[0]["model_id"] == "eoc.demo.asset" and
        restrictions[0]["operation"] == declaration["restriction_operation"] and
        restrictions[0]["domain"] == declaration["company_domain"],
        "independent_reference_install_and_upgrade": operations.keys() == expected and all(
            row["exit"] == 0 and row["tests"]["failed"] == row["tests"]["errors"] == 0 and row["tests"]["fixture_methods"]
            for row in operations.values()
        ),
    }
    return {
        "status": "PASS" if all(checks.values()) else "FAIL",
        "scope": "Static comparison to the exact independently authored reference module captured by the prior Docker run.",
        "source_revision": runtime["revision"],
        "checks": {name: bool(value) for name, value in checks.items()},
        "reference_tests": {name: row["tests"]["fixture_methods"] for name, row in operations.items()},
        "native_implementation_runtime": "NOT RUN",
        "legacy_database_upgrade": "NOT RUN",
        "browser_and_enterprise": "NOT RUN",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("design", type=Path, help="native design object with module_structure and security_design")
    args = parser.parse_args()
    payload = json.loads(args.design.read_text(encoding="utf-8"))
    report = compare(payload)
    print(json.dumps(report, indent=2))
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
