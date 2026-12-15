"""Run offline guidance on the exact synthetic matrix addon trees, without Odoo."""

import argparse
import io
import json
import sys
from collections import Counter
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
if not sys.flags.isolated:
    sys.path.insert(0, str(ROOT))

BUDGET = 12_000
REQUIREMENT = "Create a company-specific asset register with access control and lifecycle validation."
RECEIPT = ROOT / "evaluations" / "phase-11c-guidance.json"


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def exercise(project, version, revision):
    from eoc.__main__ import main
    from eoc.runner_contract import inventory
    from eoc.runtime_fixture import MODULE, build, module_version
    from eoc.versions import facts, profile

    def cli(*args):
        output = io.StringIO()
        with redirect_stdout(output):
            status = main([*args, "--project", str(project), "--json"])
        require(status == 0, f"{version} r{revision} {' '.join(args[:2])} exited {status}")
        return json.loads(output.getvalue())

    # Minimal markers exercise detection. No checkout or upstream Git identity is simulated.
    base = project / "odoo/odoo/addons/base"
    base.mkdir(parents=True)
    (base / "__manifest__.py").write_text('{"name": "Synthetic base"}\n', encoding="utf-8")
    (base / "__init__.py").touch()
    release = project / "odoo/odoo/release.py"
    release.write_text(f"version_info = ({int(version[:2])}, 0)\n", encoding="utf-8")
    addon = build(project / "custom-addons", version, revision)
    digest = inventory(addon)["sha256"]
    cli("init", "--profile", "full", "--odoo-version", version, "--edition", "community",
        "--community", "odoo", "--custom-addons", "custom-addons", "--non-interactive")
    detection = cli("versions", "detect")
    require(detection["status"] == "RESOLVED" and detection["detected_source"] == [version]
            and detection["version"] == version and detection["edition"] == "community"
            and not detection["source_revisions"], f"{version} unexpected source identity")
    cli("source", "detect")
    index = cli("scan")
    current = cli("source", "status")
    discovery = cli("discover", "asset register", "--module", MODULE)
    matches = discovery["indexed_matches"]
    counts = index["counts"]["by_kind"]
    require(index["state"] == current["state"] == "CURRENT" and matches and counts["test"] == 12
            and counts["field"] == 8 + revision and all(
                row["evidence"]["project"] == detection["project_id"] and row["evidence"]["module"] == MODULE
                and row["evidence"]["version"] == version and row["evidence"]["freshness"] == "CURRENT"
                for row in matches), f"{version} incomplete or wrong-project discovery")
    selected = cli("rules", "select", "--task", "backend", "--path", "security/groups.xml")
    rules = [row["id"] for row in selected["selected"]]
    knowledge = [row["id"] for row in cli("knowledge", "search", REQUIREMENT)]
    require({"EOC-SEC-001", "EOC-SEC-002", "EOC-ODO-005", "EOC-FE-001"} <= set(rules)
            and ("EOC-V20-001" in rules) == (version == "20.0")
            and {"EOC-KB-SEC-001", "EOC-KB-SEC-002"} <= set(knowledge), f"{version} target guidance mismatch")
    routing = {}
    for key, kind, task, expected in (
        ("architecture", "skills", "backend", "odoo-module-architecture"),
        ("design", "agents", "backend", "odoo-architect"),
        ("access", "skills", "security", "odoo-access-rights"),
        ("review", "agents", "security", "odoo-security-reviewer"),
    ):
        extra = ("--" + kind[:-1], expected) if task == "security" else ()
        route = cli(kind, "select", REQUIREMENT, "--task", task, *extra)
        require(route["primary"] == expected and route["status"] == "GUIDE_ONLY", f"{version} routing mismatch")
        routing[key] = {"primary": route["primary"], "status": route["status"], "requested": bool(extra)}
    context = cli("context", "build", "--task", "backend", "--query", REQUIREMENT,
                  "--include-source", "--include-skills", "--budget", str(BUDGET))
    selected_facts = [row["id"] for row in context.get("compatibility_facts", [])]
    by_subject = {row["subject"]: row for row in facts(version)}
    require(context["status"] == "OK" and context["version"] == version and context["edition"] == "community"
            and context["mandatory_rules"] and context["skills"] and context["source_evidence"]
            and 0 < context["estimated_units"] <= BUDGET
            and set(selected_facts) <= {row["id"] for row in by_subject.values()}
            and (selected_facts or version == "20.0"), f"{version} invalid context")
    compatibility = cli("compatibility", "check", "--module", MODULE)
    quality = cli("quality", "check", "--profile", "FAST", "--module", MODULE, "--no-store")
    checks = compatibility["checks"]
    verified = [row for row in checks if row["status"] == "VERIFIED_COMPATIBILITY"]
    unverified = [row for row in checks if row["status"] != "VERIFIED_COMPATIBILITY"]
    pin = profile(version)["revision"]
    require(not compatibility["truncated"] and compatibility["runtime_verification"] == "NOT RUN"
            and compatibility["source_revision"] is None and compatibility["evidence_revision"] == pin
            and {"manifest", "access-schema", "company-restriction"} <= {row["check"] for row in verified}
            and {"views.list", "views.action", "orm.create", "orm.write"} <= {row["symbol"] for row in verified}
            and all(row["status"] == "MISSING_EVIDENCE" for row in unverified), f"{version} static comparison failed")
    gates = Counter(row["gate_id"] for row in quality["results"])
    require(quality["status"] == "PASS" and not quality["blocking"] and gates
            and all(row["status"] == "PASS" for row in quality["results"])
            and inventory(addon)["sha256"] == digest, f"{version} FAST failed or the addon changed")
    references = ("security.access", "security.company", "security.user_groups", "views.list",
                  "views.action", "views.modifiers", "testing.transaction")
    shared = {
        "edition": detection["edition"], "detected_version": detection["version"],
        "detection": detection["status"], "observed_revision": compatibility["source_revision"],
        "evidence_revision": pin, "rules": rules, "knowledge": knowledge, "routing": routing,
        "guidance": {by_subject[s]["id"]: by_subject[s]["summary"] for s in references},
    }
    result = {
        "module_version": module_version(version, revision), "sha256": digest,
        "scan": {"state": current["state"], "counts": counts, "matches": [r["name"] for r in matches],
                 "functional_fit": discovery["functional_fit"]},
        "context": {"status": context["status"], "estimated_units": context["estimated_units"],
                    "mandatory_rules": [r["id"] for r in context["mandatory_rules"]],
                    "sources": [r["id"] for r in context["source_evidence"]], "facts": selected_facts,
                    "knowledge": [r["id"] for r in context["knowledge"]]},
        "static": {"status": compatibility["status"], "verified": len(verified),
                   "missing_evidence": [r["symbol"] for r in unverified]},
        "quality": {"profile": quality["profile"], "status": quality["status"], "checks_by_gate": gates},
    }
    return detection["project_id"], shared, result


def demonstrate():
    from eoc.runtime_fixture import MODULE, SERIES

    seen = set()
    results = {}
    with TemporaryDirectory(prefix="eoc-11c-guidance-") as directory:
        for version in SERIES:
            results[version] = {}
            for revision in (1, 2):
                project = Path(directory).resolve() / version / str(revision)
                identity, shared, result = exercise(project, version, revision)
                require(identity not in seen, "Project identity reused")
                seen.add(identity)
                if revision == 1:
                    results[version].update(shared, revisions={})
                else:
                    require(all(results[version][k] == v for k, v in shared.items()),
                            f"{version} routing changed across revisions")
                results[version]["revisions"][str(revision)] = result
    return {"schema_version": 1, "module": MODULE, "requirement": REQUIREMENT, "context_budget": BUDGET,
            "scope": "Synthetic release metadata, generated addon trees and pinned Community reference facts.",
            "runtime_verification": "NOT RUN", "projects": len(seen), "series": results}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Compare against the checked-in offline receipt")
    args = parser.parse_args()
    result = demonstrate()
    if args.check:
        require(result == json.loads(RECEIPT.read_text(encoding="utf-8")), "Offline guidance receipt differs")
        print(f"Checked {result['projects']} offline fixture projects.")
    else:
        print(json.dumps(result, indent=2, sort_keys=True, ensure_ascii=True))


if __name__ == "__main__":
    main()
