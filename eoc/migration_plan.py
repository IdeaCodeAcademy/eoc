"""Evidence-linked, read-only migration planning. No execution or provider calls."""

import math
import re
from collections import Counter, defaultdict
from itertools import pairwise

from .migration_assessment import customizations, data_mappings, edition_transition
from .migration_graph import dependencies
from .source_parse_types import SECRET_MARKER
from .versions import profile

LEVELS = ("LOW", "MEDIUM", "HIGH", "CRITICAL")
FACTORS = {
    "coverage": ("HIGH", "Resolve incomplete source or target coverage."),
    "dependency": ("HIGH", "A dependency is blocked, missing, cyclic or ambiguous."),
    "complexity": ("MEDIUM", "Review ordering across transitive dependencies."),
    "models": ("MEDIUM", "Check changed model declarations and inherited behavior."),
    "fields": ("MEDIUM", "Validate field declarations and all dependent views."),
    "api": ("HIGH", "Check changed signatures, overrides and affected callers."),
    "criticality": ("HIGH", "The operator supplied business criticality."),
    "edition": ("HIGH", "Private implementation or data needs an authorized review."),
    "stored": ("HIGH", "A possible persistence impact requires reconciliation."),
    "loss": ("CRITICAL", "Potential data loss requires a preservation plan."),
    "security": ("HIGH", "Revalidate role grants, denials and multi-company restrictions."),
    "integration": ("HIGH", "Verify interface owners, service contracts and test endpoints."),
    "tests": ("MEDIUM", "No test declaration was observed for this module."),
    "runtime": ("MEDIUM", "Runtime migration and regression outcomes are unknown."),
    "frontend": ("MEDIUM", "Review views and browser behavior on the target."),
    "unsupported": ("HIGH", "The selected series lacks sampled implementation evidence."),
}
# Illustrative engineering hours per scoped module. No customer productivity data.
RATES = {
    "discovery": (1, 2, 4), "functional_analysis": (1, 3, 6),
    "backend": (2, 6, 16), "frontend": (1, 4, 10), "security": (1, 3, 8),
    "integration": (2, 6, 16), "data_preparation": (2, 6, 16),
    "testing": (2, 4, 12), "uat_preparation": (1, 2, 4),
    "documentation": (1, 2, 4), "deployment_preparation": (1, 3, 6),
}
COLUMNS = ("optimistic", "expected", "pessimistic")
ID = re.compile(r"[A-Za-z_][A-Za-z0-9_.-]{0,199}")
FEATURE_KEYS = {"module", "name", "purpose", "model", "field", "method", "target_module", "target_model",
                "target_field", "target_method", "configuration", "oca_module", "enterprise_module",
                "service", "stored", "retire"}
UNITS = {"hours", "person_days", "points"}


def _number(value):
    return type(value) in (float, int) and 0 < value <= 1_000_000 and math.isfinite(value)


def _id(value):
    return isinstance(value, str) and bool(ID.fullmatch(value))


def _label(value):
    return (isinstance(value, str) and value.isprintable() and value.strip() and len(value) <= 300
            and not SECRET_MARKER.search(value))


def validate_options(options):
    """Validate strictly before computing graph scope or consulting operator rates."""
    keys = {"modules", "criticality", "risk_policy", "effort", "features", "services"}
    if not isinstance(options, dict) or options.keys() - keys:
        raise ValueError("Unsupported migration planning option.")
    modules = options.get("modules", [])
    if not isinstance(modules, list) or not all(map(_id, modules)) or len(set(modules)) != len(modules):
        raise ValueError("Expected unique technical module names.")
    for key in ("criticality", "risk_policy"):
        levels = options.get(key, {})
        if not isinstance(levels, dict) or any(v not in LEVELS or not _id(k) for k, v in levels.items()):
            raise ValueError("Expected a mapping to risk levels LOW through CRITICAL.")
        if key == "risk_policy" and levels.keys() - FACTORS.keys():
            raise ValueError("Unknown risk factor.")
    features = options.get("features", [])
    seen = set()
    if not isinstance(features, list) or len(features) > 500:
        raise ValueError("Provide at most 500 functional requirements.")
    for row in features:
        if (not isinstance(row, dict) or row.keys() - FEATURE_KEYS or not _id(row.get("module"))
                or not _label(row.get("name")) or (row["module"], row["name"]) in seen):
            raise ValueError("Each feature needs a unique name and technical module.")
        seen.add((row["module"], row["name"]))
        for key, val in row.items():
            if key in ("stored", "retire"):
                valid = type(val) is bool
            elif key in ("name", "purpose", "service"):
                valid = _label(val)
            else:
                valid = _id(val)
            if not valid:
                raise ValueError("Expected technical references and plain display labels for features.")
        if (sum(k in row for k in ("configuration", "target_method", "target_field")) > 1
                or ("target_method" in row or "target_field" in row) and not ({"target_model", "model"} & row.keys())):
            raise ValueError("Choose one target reference and specify a model for field or method matches.")
        if {"field", "method"} <= row.keys() or ({"field", "method"} & row.keys() and "model" not in row):
            raise ValueError("Choose one source member and specify its technical model.")
    services = options.get("services", {})
    if not isinstance(services, dict) or any(not _id(k) or not isinstance(v, list) or not all(map(_label, v))
                                            for k, v in services.items()):
        raise ValueError("External services must be plain names grouped by module.")
    effort = options.get("effort", {})
    if (not isinstance(effort, dict)
            or effort.keys() - {"unit", "hours_per_day", "hours_per_point", "team_capacity", "rates"}
            or not isinstance(effort.get("unit", "points"), str) or effort.get("unit", "points") not in UNITS
            or any(not _number(effort[key]) or effort[key] < 0.01
                   for key in ("hours_per_day", "hours_per_point", "team_capacity") if key in effort)):
        raise ValueError("Check effort units and positive working capacity.")
    rates = effort.get("rates", {})
    if (not isinstance(rates, dict) or rates.keys() - RATES.keys()
            or any(not isinstance(v, list) or len(v) != 3 or not all(map(_number, v)) or v != sorted(v)
                   for v in rates.values())):
        raise ValueError("Expected ascending optimistic, expected and pessimistic hour rates by category.")
    return options


def _highest(levels):
    return max(levels, key=LEVELS.index, default="UNKNOWN")


def risks(source, target, diffs, graph, replacements, mappings, options):
    """Severity and confidence remain separate even for a partially indexed target."""
    changes, evidence, tests = defaultdict(Counter), defaultdict(list), Counter()
    for row in source["rows"]:
        if row["kind"] == "test":
            tests[row["module"]] += 1
    for diff in diffs:
        if diff["status"] == "UNCHANGED":
            continue
        for key in {diff["module"], *diff.get("affected_modules", [])}:
            if key not in graph["transitive"]:
                continue
            changes[key][diff["kind"]] += 1
            if diff["status"] == "UNVERIFIED":
                changes[key]["uncertain"] += 1
            if len(evidence[key]) < 8:
                evidence[key].append({"kind": diff["kind"], "name": diff["name"], "status": diff["status"],
                                      "before": diff.get("before"), "after": diff.get("after")})
    external = {r["module"] for r in graph["external"]}
    private = {r["module"] for r in replacements if r.get("requires_private_review")}
    data = {r["module"] for r in mappings}
    loss = {r["module"] for r in mappings if r["preservation_risk"] == "CRITICAL"}
    unsupported = any(profile(s["version"])["status"] != "STATIC_VERIFIED" for s in (source, target))
    incomplete = any(not snap["coverage"].get("complete") for snap in (source, target))
    missing_private = any(s["edition"] == "enterprise" and not s["coverage"].get("enterprise") for s in (source, target))
    criticality, policy = options.get("criticality", {}), options.get("risk_policy", {})
    features = defaultdict(list)
    for item in replacements:
        if item["scope"] == "feature":
            features[item["module"]].append(item["name"])
    rows = []
    for module in graph["roots"] or ["*"]:
        delta = changes[module]
        deps = graph["transitive"].get(module, [])
        hidden = (incomplete or module not in source["modules"] or not target["modules"]
                  or delta["uncertain"] or missing_private)
        flags = {
            "coverage": hidden, "unsupported": unsupported, "dependency": module in graph["blocked"],
            "complexity": len(deps) > 1, "models": delta["model"], "fields": delta["field"],
            "api": delta["method"], "criticality": module in criticality, "edition": missing_private
            or module in private or any(graph["origins"][name]["source"] == "enterprise"
                                         for name in [module, *deps] if name in graph["origins"]),
            "stored": module in data, "loss": module in loss, "security": delta["security"],
            "integration": any(n in external for n in [module, *deps]), "tests": not tests[module],
            "runtime": True, "frontend": delta["xml"] or delta["frontend"],
        }
        factors = []
        for key, enabled in flags.items():
            if enabled:
                baseline, reason = FACTORS[key]
                if key == "criticality":
                    baseline = criticality[module]
                severity = policy.get(key, baseline)
                # Conservative floors for missing evidence, blockers and potential loss.
                if key in ("loss", "coverage", "unsupported", "dependency", "criticality"):
                    severity = _highest([baseline, severity])
                factors.append({"factor": key, "risk": severity, "reason": reason})
        risk = _highest(f["risk"] for f in factors)
        if module == "*" and not source["modules"] and not target["modules"]:
            risk = "UNKNOWN"
        rows.append({"module": module, "name": module, "risk": risk, "confidence": "LOW" if hidden or unsupported
                     else "MEDIUM", "factors": factors, "evidence": evidence[module],
                     "source_snapshot": source.get("id"), "target_snapshot": target.get("id"),
                     "features": features[module], "affected_dependencies": deps, "changes": dict(sorted(delta.items())),
                     "declared_tests": tests[module], "runtime": "NOT RUN"})
    return rows


def estimate(risk_rows, options):
    settings = options.get("effort", {})
    unit = settings.get("unit", "points")
    hours = settings.get("hours_per_day", 8)
    points = settings.get("hours_per_point", 4)
    capacity = settings.get("team_capacity")
    unit_size = {"hours": 1, "person_days": hours, "points": points}[unit]
    overrides = settings.get("rates", {})
    rates = {**RATES, **overrides}
    modules, categories = [], []
    for row in risk_rows:
        if row["module"] == "*":
            continue
        flags = {r["factor"] for r in row["factors"]}
        include = {"frontend": "frontend", "integration": "integration", "security": "security",
                   "data_preparation": "stored"}
        used = [k for k in rates if k not in include or include[k] in flags or "coverage" in flags]
        modules.append({"module": row["module"], "categories": used, "unit": unit,
                        **{column: round(sum(rates[k][i] for k in used) / unit_size, 2)
                           for i, column in enumerate(COLUMNS)}})
    for k, rate in rates.items():
        count = sum(k in r["categories"] for r in modules)
        categories.append({"name": k, "module_count": count, "hours_per_module": list(rate),
                           "basis": "operator" if k in overrides else "illustrative",
                           **{col: round(rate[i] * count / unit_size, 2) for i, col in enumerate(COLUMNS)}})
    return {
        "unit": unit, "status": "CONDITIONAL" if modules else "UNKNOWN",
        **{col: round(sum(r["hours_per_module"][i] * r["module_count"] for r in categories)
                      / unit_size, 2) if modules else None for i, col in enumerate(COLUMNS)},
        "categories": categories, "modules": modules, "hours_per_day": hours, "hours_per_point": points,
        "effective_team_hours_per_week": capacity, "calendar_duration": "UNKNOWN",
        "basis": "Operator rates" if len(overrides) == len(rates) else "Includes illustrative rates",
        "limitations": ["One work unit per scoped module and applicable category. No binding quotation.",
                        "Check business scope, volumes, vendor constraints, UAT and rehearsal outcomes separately.",
                        "Capacity is an effective team input. Staff count alone cannot predict duration."],
    }


def paths(source, target):
    start = (source["version"], source["edition"])
    end = (target["version"], target["edition"])
    scenarios = []
    if start[0] != end[0] and start[1] != end[1]:
        scenarios.extend([("A", [start, (end[0], start[1]), end]), ("B", [start, (start[0], end[1]), end])])
    scenarios.append(("C" if scenarios else "Direct", [start, end]))
    results = []
    for name, steps in scenarios:
        stages = []
        for left, right in pairwise(steps):
            cross = left[1] != right[1]
            stages.append({"from": " ".join(left), "to": " ".join(right),
                           "edition_risk": "HIGH" if cross else "MEDIUM",
                           "data": "Map edition-specific records and preserve private references." if cross
                           else "Review changed field semantics and identifier reconciliation.",
                           "custom_work": "Revalidate addon compatibility, security and integration contracts.",
                           "acceptance": "Isolated restore, data reconciliation, regression and owner sign-off."})
        edition_change = start[1] != end[1]
        staged = len(steps) > 2
        results.append({
            "name": name, "status": "UNVERIFIED", "steps": stages,
            "source_coverage": {side: snap["coverage"].get("complete", False)
                                for side, snap in (("source", source), ("target", target))},
            "intermediate_evidence": "UNVERIFIED" if staged else "NOT APPLICABLE",
            "official_upgrade_support": "UNVERIFIED", "community_tooling": "Verify availability for each exact hop.",
            "engineering": "Review custom mappings and replacement modules before an isolated rehearsal.",
            "tools_required": ["Authorized snapshots", "Compatible runtime for every hop", "Reconciliation tools"],
            "edition_risk": "HIGH" if edition_change else "MEDIUM",
            "rollback": "Preserve and prove a restore point per intermediate stage." if staged
            else "Rehearse complete source restoration before crossing the combined boundary.",
            "continuity": "Plan separate freeze and validation windows per hop." if staged
            else "One coordinated window concentrates change and recovery risk.",
            "decision": "Assess the version upgrade before changing editions." if name == "A"
            else "Prove replacements before changing versions." if name == "B"
            else "Validate the direct route only after proving every conversion on an isolated copy.",
            "operational_dependencies": ["Authorized access", "Restore rehearsal", "Business outage approval"],
        })
    return results


STAGES = (
    ("Source inventory", "source-researcher", "Snapshots, authorized roots and pinned revisions", "Inventory reviewed"),
    ("Functional discovery", "business-analyst", "Signed business scenarios", "Business scope confirmed"),
    ("Customization classification", "gap-analyst", "Feature evidence and retained records", "Replacement decisions reviewed"),
    ("Dependency resolution", "architect", "Dependency and reverse-impact graph", "Every blocker resolved or deferred"),
    ("Target environment preparation", "devops-engineer", "Runtime matrix and private sandbox", "Isolation demonstrated"),
    ("Core compatibility changes", "migration-engineer", "Target API and declaration evidence", "Port strategy approved"),
    ("Custom addon adaptation", "backend-developer", "Changed declarations and caller references", "Adaptation tests reviewed"),
    ("Data transformation planning", "migration-engineer", "Mapping and retention approvals", "Reconciliation criteria agreed"),
    ("Integration validation", "integration-engineer", "Authorized service fixtures", "Failure and retry behavior checked"),
    ("Regression testing", "qa-engineer", "Independent suite results", "Critical flows and denials verified"),
    ("UAT preparation", "functional-consultant", "Role-based acceptance scripts", "Business owner sign-off recorded"),
    ("Cutover planning", "release-manager", "Outage window and accountability", "Human decision and stop conditions defined"),
    ("Rollback planning", "release-manager", "Backup verification and restore evidence", "Recovery objectives proven"),
    ("Post-migration verification", "qa-engineer", "Signed balances, permissions and monitoring", "Owners accept reconciliation"),
)


# Split the category budgets across steps only to make scope and effort traceable.
# No one stage claims the full project budget.
_ALLOCATION = (
    {"discovery": 0.5}, {"functional_analysis": 0.5}, {"functional_analysis": 0.5},
    {"discovery": 0.5}, {"deployment_preparation": 0.25}, {"backend": 0.25},
    {"backend": 0.75, "frontend": 1, "security": 1}, {"data_preparation": 1},
    {"integration": 1}, {"testing": 0.75}, {"uat_preparation": 1},
    {"deployment_preparation": 0.5}, {"deployment_preparation": 0.25},
    {"testing": 0.25, "documentation": 1},
)


def _stage_cost(estimation, categories, stage, module):
    shares = _ALLOCATION[stage - 1]
    factor = {"points": estimation["hours_per_point"], "hours": 1,
              "person_days": estimation["hours_per_day"]}[estimation["unit"]]
    rates = [row for row in estimation["categories"] if row["name"] in shares and row["name"] in categories]
    return {"unit": estimation["unit"], **{
        col: round(sum(r["hours_per_module"][i] * (1 if module else r["module_count"])
                       * shares[r["name"]] for r in rates) / factor, 2)
        if estimation["status"] == "CONDITIONAL" else None for i, col in enumerate(COLUMNS)}}


def plan(graph, risk_rows, estimation):
    by_module = {row["module"]: row for row in risk_rows}
    order = [k for k in graph["order"] if k in by_module]
    names = [*order, *sorted(by_module.keys() - set(order))]
    blocked = set(graph["blocked"])
    costs = {row["module"]: row for row in estimation["modules"]}
    ids = {name: f"WP07-{i:03d}" for i, name in enumerate(names, 1)}
    overall = _highest([r["risk"] for r in risk_rows if r["risk"] != "UNKNOWN"])
    result = []
    for i, (stage, role, evidence, acceptance) in enumerate(STAGES, 1):
        split = i == 7
        for name in (names if split else ["*"]):
            needs = [] if i == 1 else list(ids.values()) if i == 8 else [f"WP{i - 1:02d}"]
            if split:
                needs.extend(ids[key] for key in graph["transitive"].get(name, [])
                             if key in ids and key not in blocked)
            blockers = [k for k in graph["blocking"] if not split or k["module"] == name
                        or k["module"] in graph["transitive"].get(name, [])]
            used = costs.get(name, {}).get("categories", []) if split else RATES
            cost = _stage_cost(estimation, used, i, split)
            result.append({"id": ids[name] if split else f"WP{i:02d}", "module": name, "name": stage,
                           "feature": ", ".join(by_module[name]["features"]) or "Module compatibility" if split else "Project",
                           "role": f"odoo-{role}", "dependencies": needs,
                           "risk": by_module[name]["risk"] if split else overall,
                           "effort": cost, "effort_scope": "Module allocation" if split else "Stage allocation",
                           "evidence": evidence, "acceptance": acceptance, "approval_required": True,
                           "blockers": blockers, "status": "BLOCKED" if blockers and i >= 4 else "PROPOSED"})
    return result


def _regression(risk_rows):
    checks = {
        "runtime": "Test a fresh install and an isolated upgrade with rollback and reconciliation.",
        "security": "Exercise allowed and denied operations per company, role and active company set.",
        "frontend": "Load composed views and test web interactions, templates, assets and navigation.",
        "stored": "Reconcile archived records, IDs, attachments, balances and company-specific values.",
        "api": "Check overrides, batch behavior, keyword callers and return contracts.",
        "edition": "Test replacement workflows and historical private references with authorized owners.",
        "integration": "Test simulated service errors, retries, duplicates and outage handling.",
        "dependency": "Verify every dependency in an isolated target before accepting its dependants.",
        "coverage": "Close evidence gaps and rerun the comparison before accepting a migration path.",
    }
    return [{"module": row["module"], "name": key, "action": checks[key], "status": "NOT RUN"}
            for row in risk_rows for flag in row["factors"] if (key := flag["factor"]) in checks]


def assess(source, target, diffs, options=None):
    """Plan review work with deterministic evidence, without connecting to a database."""
    options = validate_options({} if options is None else options)
    if source.get("project_id") != target.get("project_id"):
        raise ValueError("Cannot combine snapshots from different migration projects.")
    services = {key: list(values) for key, values in options.get("services", {}).items()}
    for feature in options.get("features", []):
        if feature.get("service"):
            services.setdefault(feature["module"], []).append(feature["service"])
    options = {**options, "services": services}
    graph = dependencies(source, target, options)
    replacements = customizations(source, target, diffs, graph, options)
    edition = edition_transition(source, target, replacements, graph)
    mappings = data_mappings(diffs, replacements)
    risk_rows = risks(source, target, diffs, graph, replacements, mappings, options)
    estimation = estimate(risk_rows, options)
    return {"dependencies": graph, "replacements": replacements, "edition": edition, "mappings": mappings,
            "risks": risk_rows, "estimate": estimation, "plan": plan(graph, risk_rows, estimation),
            "paths": paths(source, target), "regression": _regression(risk_rows)}

