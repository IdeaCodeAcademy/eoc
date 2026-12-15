"""Orchestrate directional comparisons, scoped evidence and human review. No execution adapters."""

from collections import Counter

from .distribution import VERSION, resource_root
from .migration_diff import compare, compare_facts
from .migration_plan import assess
from .migration_snapshot import SIDES, capture, require, summary
from .versions import profile

HANDOFFS = {
    "Functional assessment": ("business-analyst", "functional-consultant", "gap-analyst"),
    "Technical assessment": ("source-researcher", "architect", "backend-developer", "frontend-developer"),
    "Edition dependency assessment": ("security-reviewer", "functional-consultant"),
    "Data compatibility assessment": ("migration-engineer", "integration-engineer"),
    "Test strategy": ("qa-engineer", "security-reviewer"),
    "Migration readiness report": ("release-manager", "architect"),
}
UPGRADE = "https://github.com/odoo/documentation/blob/3e36c432c5f4ffe86e1d6be3219f6ad0ede7dd57/content/administration/upgrade.rst#L57-L63"


def _review(target, config):
    from .knowledge import load_knowledge
    from .knowledge_index import search
    from .target_selection import agents_for
    from .workflow_catalog import load_workflow_catalog, plan_workflow

    root = resource_root()
    version, edition = target["version"], target["edition"]
    catalog = load_workflow_catalog(root)
    roles = agents_for(catalog.agents, version, edition, revision=target.get("revision"))
    handoffs = []
    for title, owners in HANDOFFS.items():
        names = ["odoo-" + n for n in owners]
        supported = all(roles.agents[name].applies(version, edition) for name in names)
        handoffs.append({"name": title, "roles": names, "status": "REVIEW_REQUIRED" if supported else "UNVERIFIED",
                         "template": "templates/migration-handoff.md", "approval": "Human decision required"})
    workflow = {"name": "migration-analysis", "execution": "NOT RUN", "status": "UNVERIFIED"}
    if all(r["status"] == "REVIEW_REQUIRED" for r in handoffs):
        task = {"query": "Migration analysis", "version": version, "edition": edition}
        try:
            plan = plan_workflow(catalog, task, "migration-analysis")
        except ValueError:
            workflow["reason"] = "One or more workflow prerequisites are incompatible with this target."
        else:
            workflow.update(status=plan["status"], stages=plan["included"], selection=plan["selection"]["primary_agent"])
    knowledge = load_knowledge(root)
    leads = []
    for feature in config.get("options", {}).get("features", []):
        matches = search(knowledge, feature["name"], version=version, edition=edition, limit=3,
                         community_revision=target.get("revision"), force_fallback=True)
        leads.append({"module": feature["module"], "name": feature["name"],
                      "ids": [item["id"] for item in matches], "scope": "Discovery leads only"})
    skill = roles.skills.skills["odoo-version-migration"]
    return {"handoffs": handoffs, "workflow": workflow, "knowledge": leads, "ai_assessment": "NOT RUN",
            "skill": skill.name if skill.applies(version, edition) else None}


def comparison(source, target, *, kind=None, module=None, model=None, name=None):
    require(source["project_id"] == target["project_id"], "Cross-project comparison refused.")
    results = compare(source, target) + compare_facts(source, target)
    filters = {"kind": kind, "module": module, "model": model, "name": name}
    return [row for row in results if all(not val or row.get(k) == val for k, val in filters.items())]


def compare_report(source, target, **filters):
    rows = comparison(source, target, **filters)
    return {"status": "OBSERVED" if rows else "UNVERIFIED", "runtime": "NOT RUN",
            "source": summary(source), "target": summary(target), "filters": filters,
            "counts": dict(Counter(row["status"] for row in rows)), "differences": rows,
            "scope": "Static declarations only. Missing observations in an incomplete scope do not prove removal."}


def analyze_pair(source, target, config):
    differences = comparison(source, target)
    result = assess(source, target, differences, config.get("options", {}))
    covered = all(s["coverage"]["complete"] for s in (source, target))
    registered = all(profile(s["version"])["status"] == "STATIC_VERIFIED" for s in (source, target))
    cross = source["edition"] != target["edition"]
    recommendation = ("Compare the staged boundaries first. Require separate edition and version rehearsals."
                      if cross else "Review the direct path after closing evidence and dependency gaps.")
    if cross and source["version"] == target["version"]:
        recommendation = "Review the edition change at the same version. Rehearse preservation and replacement separately."
    return {"schema": 1, "name": config["name"], "product": VERSION, "synthetic": config.get("synthetic", False),
            "source": summary(source), "target": summary(target),
            "status": "UNVERIFIED" if not registered else "OBSERVED" if covered else "PARTIAL",
            "method": "Deterministic static analysis", "runtime": "NOT RUN", "production": "BLOCKED",
            "differences": differences, "counts": dict(Counter(row["status"] for row in differences)),
            "risk_distribution": dict(Counter(r["risk"] for r in result["risks"])),
            "recommendation": recommendation, "vendor": {
                "review_date": "2026-12-15", "service": "https://upgrade.odoo.com/",
                "documentation": UPGRADE, "community_tooling": "https://github.com/OCA/OpenUpgrade",
                "edition_change": "OUTSIDE_UPGRADE_SCOPE" if cross else "NOT_APPLICABLE",
                "eligibility": "UNVERIFIED", "note": "Confirm entitlement, hosting, exact versions and module coverage."},
            "decisions": ["Confirm authorized sources, installed modules and functional acceptance.",
                          "Review replacement scope, retained histories and unresolved dependencies.",
                          "Approve isolated rehearsal, reconciliation and restore criteria before any cutover."],
            **result, **_review(target, config)}


def analyze(root, config, *, write=True, memory=False):
    source, target = (capture(root, config, side, write=write) for side in SIDES)
    result = analyze_pair(source, target, config)
    result["quality"] = []
    if write:
        from .compatibility import check
        from .migration_snapshot import _sources

        for src in _sources(root, config, "source")[0]:
            if src.type != "custom":
                continue
            for module, meta in sorted(source["modules"].items()):
                if meta["source"] != src.name:
                    continue
                if not target.get("revision") or target.get("dirty"):
                    result["quality"].append({"module": module, "status": "UNVERIFIED", "checks": [],
                                              "reason": "A clean target revision is required."})
                    continue
                status = check(src.path, version=target["version"], edition=target["edition"],
                               module=module, revision=target["revision"])
                result["quality"].append({"module": module, "status": status["status"],
                                          "reason": status.get("reason"), "checks": status["checks"]})
    result["lessons"] = []
    if memory and source["version"] != target["version"]:
        from .memory_search import search
        from .memory_store import MemoryStore

        store = MemoryStore(root, root=resource_root(), allow_organization=False, allow_source=False,
                            revision=target["revision"])
        if store.exists:
            found = search(store, migration_from=source["version"], version=target["version"],
                           edition=target["edition"], memory_type="migration_lesson", scope="project", limit=10)
            result["lessons"] = [{"id": r["id"], "status": "Review separately"} for r in found["selected"]]
    return result
