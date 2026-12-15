"""Static candidates for business review, retention and reconciliation. Never mutates source data."""

from collections import Counter, defaultdict

from .source_analysis import discover
from .versions import facts

_WEB = {"component", "service", "registry", "patch", "template", "asset", "js_module"}
_DATA_CHECKS = {
    "DATA_LOSS_RISK": "Preserve source values and reconcile record counts and unmatched identifiers.",
    "REQUIRED_VALUE_BACKFILL_REVIEW": "Count missing values and review proposed defaults by company.",
    "RELATION_REMAPPING": "Verify every relation, inverse and unresolved external identifier.",
    "SELECTION_MAPPING": "Compare source and target distributions, including retired values.",
    "RECOMPUTE_REVIEW": "Reconcile stored and independently calculated values by company.",
    "DATA_TRANSFORMATION_REVIEW": "Check conversion semantics, precision and round-trip examples.",
    "EXTERNAL_ID_REVIEW": "Reconcile namespace, ownership and references to historical identifiers.",
    "ATTACHMENT_REVIEW": "Reconcile document ownership, checksums, attachment links and access controls.",
    "ARCHIVE_REVIEW": "Compare historical active and archived populations independently.",
}


def _origin(row, snapshot):
    return (row.get("evidence", {}).get("origin") or row.get("origin")
            or snapshot["modules"].get(row["module"], {}).get("origin"))


def reference(row):
    evidence = row.get("evidence", {})
    return {"module": row["module"], "kind": row["kind"], "name": row["name"], "model": row.get("model"),
            **{k: evidence[k] for k in ("path", "line_start", "revision", "fingerprint") if k in evidence}}


def _stored(row):
    traits = row.get("traits", {})
    return (row["kind"] == "field" and traits.get("store") is not False
            and not (traits.get("compute") and not traits.get("store")))


def _symbols(rows):
    index = defaultdict(list)
    for row in rows:
        if row["kind"] in {"model", "field", "method", "view", "action", "access", "rule", "group", "template"}:
            index[row["kind"]].append(row["name"])
        if _stored(row):
            index["stored_or_possible"].append(row["name"])
        if row.get("traits", {}).get("record_model", row.get("record_model")) == "ir.cron":
            index["cron"].append(row["name"])
        if row.get("traits", {}).get("record_model", row.get("record_model")) == "ir.actions.report":
            index["reports"].append(row["name"])
        if row["kind"] == "method" and (row.get("super_calls") or row.get("traits", {}).get("super_calls")):
            index["overrides"].append(row["name"])
        if row["kind"] in _WEB:
            index["frontend"].append(row["name"])
    return {k: sorted(set(v)) for k, v in sorted(index.items())}


def _references(row):
    """Potential provider references. Inherited members can have several providers."""
    traits = row.get("traits", {})
    refs = traits.get("references", {})
    model = row.get("model")
    if model:
        yield ("model", model, model)
    if row["kind"] in {"method", "field"}:
        yield (row["kind"], model, row["name"])
    for name in [*(traits.get("inherits") or row.get("inherits") or []), *(refs.get("models") or []), traits.get("comodel")]:
        if isinstance(name, str):
            yield ("model", name, name)
    for field in [*(traits.get("fields") or row.get("fields") or []), *(refs.get("fields") or [])]:
        if isinstance(field, str):
            yield ("field", model, field.removeprefix("self."))
    for view in [row.get("inherit_id"), traits.get("parent"), *(traits.get("xml_refs") or row.get("xml_refs") or [])]:
        if isinstance(view, str):
            yield ("xml", None, view)


def _private_index(source):
    providers = defaultdict(set)
    for row in source["rows"]:
        if _origin(row, source) == "enterprise":
            if row.get("xml_id") or row["kind"] in {"view", "action", "group", "xmlid", "template"}:
                providers["xml", None, row.get("xml_id") or row["name"]].add(row["module"])
            if row["kind"] in {"field", "model", "method"}:
                providers[row["kind"], row.get("model"), row["name"]].add(row["module"])
    return providers


def _matches(feature, allowed):
    model = feature.get("target_model") or feature.get("model")
    settings = feature.get("configuration")
    member = feature.get("target_method") or feature.get("target_field")
    kind = "method" if feature.get("target_method") else "field" if feature.get("target_field") else "model"
    module = feature.get("target_module")
    candidates = []
    if settings or model:
        for row in allowed:
            if module and row["module"] != module:
                continue
            if settings:
                match = (row["kind"] == "field" and row.get("model") == "res.config.settings"
                         and row["name"] == settings)
            else:
                match = row["kind"] == kind and row.get("model") == model and row["name"] == (member or model)
            if match:
                candidates.append(reference(row))
    return candidates


def _feature(feature, rows, target, available, private, graph, changes, pin_facts):
    module = feature["module"]
    origins = graph["origins"]
    required = {d for d in graph["transitive"].get(module, []) if origins[d]["source"] == "enterprise"}
    selection = next((kind for kind in ("field", "method") if kind in feature), None)
    if selection:
        rows = [row for row in rows if row["kind"] == selection and row["name"] == feature[selection]
                and row.get("model") == feature["model"]]
    evidence = []
    for row in rows:
        for key in _references(row):
            if private.get(key):
                required.update(private[key])
                evidence.append(reference(row))
                break
    if feature.get("enterprise_module"):
        required.add(feature["enterprise_module"])
    if "web_enterprise" in graph["transitive"].get(module, []):
        required.add("web_enterprise")
    standard = _matches(feature, available["community"])
    config = bool(feature.get("configuration"))
    exact = bool(standard and (config or feature.get("target_method") or feature.get("target_field")))
    oca = feature.get("oca_module")
    oca_present = bool(oca and target["modules"].get(oca, {}).get("origin") == "oca")
    hint = feature.get("purpose") or feature["name"]
    # A Phase 3 lexical search provides leads only. It cannot determine feature parity.
    hits = []
    for origin in ("community", "oca", "enterprise"):
        if (origin == "community" and standard) or not available[origin]:
            continue
        matches = discover(available[origin], hint, limit=3)["candidates"]
        hits.extend({**reference(r), "origin": origin} for r in matches)
    stored = feature.get("stored", False) or any(_stored(row) for row in rows)
    privilege_gap = bool(required) and target["edition"] == "community"
    blockers = graph["impact"].get(module, [])
    reasons = []
    if standard:
        reasons.append("Matched a target declaration. Verify workflow, access rules and data semantics.")
    if oca:
        reasons.append("Review OCA licensing and compatibility." if oca_present else "OCA manifest is unverified.")
    if required:
        reasons.append("Check private dependencies and inherited behavior with authorized evidence.")
    if not rows:
        status = "UNVERIFIED"
        reasons.append("Source declarations are missing.")
    elif feature.get("retire"):
        status = "RETIRE_CANDIDATE"
        reasons.append("The operator requested a retirement review. No deletion is authorized.")
    elif exact:
        status = "CONFIGURE_INSTEAD" if config else "STANDARD_REPLACEMENT"
    elif standard or oca_present:
        status = "PARTIAL_REPLACEMENT"
    elif not target["modules"] or not any(k in changes for k in ("MODIFIED", "REMOVED", "UNCHANGED")):
        status = "UNVERIFIED"
        reasons.append("Collect target feature evidence before classifying the port.")
    elif changes["REMOVED"] and target["coverage"].get("complete") and privilege_gap:
        status = "REWRITE"
    elif privilege_gap or changes["REMOVED"]:
        status = "MAJOR_REFACTOR"
    elif changes["MODIFIED"]:
        status = "MINOR_ADAPTATION"
    elif changes["UNCHANGED"] and target["coverage"].get("complete"):
        status = "KEEP"
    else:
        status = "UNVERIFIED"
    if not reasons:
        reasons.append("Review the affected declarations against the intended business outcome.")
    result = {
        "module": module, "name": feature["name"], "scope": "feature", "purpose": hint, "status": status,
        "functional_fit": "UNVERIFIED", "reasons": reasons, "evidence": standard, "search_leads": hits,
        "fact_ids": pin_facts, "source_references": evidence or [reference(row) for row in rows[:3]],
        "requires_private_review": bool(required),
        "private_dependencies": sorted(required), "stored_data_review": stored,
        "oca": {"module": oca, "status": "OCA_CANDIDATE" if oca_present else "UNVERIFIED"} if oca else None,
        "dependent_modules": blockers, "retirement_allowed": False,
        "approval_required": ["Business owner sign-off", "Preservation and retention review",
                              "Dependency closure and replacement acceptance", "Reconciled isolated rehearsal"],
    }
    return result


def customizations(source, target, diffs, graph, options):
    """Group independently assessed features, preserving conflicting recommendations."""
    rows = defaultdict(list)
    for row in source["rows"]:
        if row["module"] in graph["roots"]:
            rows[row["module"]].append(row)
    available = defaultdict(list)
    for row in target["rows"]:
        available[_origin(row, target)].append(row)
    private = _private_index(source)
    changes = defaultdict(Counter)
    for diff in diffs:
        for module in {diff["module"], *diff.get("affected_modules", [])}:
            changes[module][diff["status"]] += 1
    features = defaultdict(list)
    for feature in options.get("features", []):
        features[feature["module"]].append(feature)
    results = []
    # Public facts are optional references and are filtered by target pin.
    samples = (facts(target["version"], target["edition"], revision=target.get("revision"))
               if target.get("revision") and not target.get("dirty") else [])
    for name in graph["roots"]:
        if graph["origins"][name]["source"] != "custom" and name not in features:
            continue
        source_rows = rows[name]
        symbols = _symbols(source_rows)
        refs = [f["id"] for f in samples if (("access" in symbols or "rule" in symbols)
                and f["subject"] in ("security.access", "security.company"))
                or ("view" in symbols and f["subject"] in ("views.list", "views.modifiers"))]
        purpose = next((r.get("display_name") for r in source_rows
                        if r["kind"] == "module" and r.get("display_name")), name)
        requested = features[name] or [{"module": name, "name": purpose}]
        reviews = [_feature(item, source_rows, target, available, private, graph, changes[name], refs)
                   for item in requested]
        statuses = {r["status"] for r in reviews}
        decision = next(iter(statuses)) if len(statuses) == 1 else "PARTIAL_REPLACEMENT"
        if decision in {"STANDARD_REPLACEMENT", "CONFIGURE_INSTEAD"} and len(source_rows) > 1:
            decision = "PARTIAL_REPLACEMENT"
        results.append({"module": name, "name": purpose, "scope": "module", "status": decision,
                        "purpose": purpose, "symbols": symbols, "changes": dict(sorted(changes[name].items())),
                        "services": options.get("services", {}).get(name, []), "retirement_allowed": False,
                        "functional_fit": "UNVERIFIED", "approval_required": reviews[0]["approval_required"],
                        "dependent_modules": graph["impact"].get(name, []),
                        "reasons": ["Review the feature decisions and outstanding dependency and data gaps together."],
                        "evidence": [reference(r) for r in source_rows if r["kind"] == "module"]})
        results.extend(reviews)
    return results


def edition_transition(source, target, replacements, graph):
    rows = []
    seen = set()
    for item in replacements:
        if item["scope"] != "feature":
            continue
        private = item["private_dependencies"]
        seen.update(private)
        gap = bool(private) and target["edition"] == "community"
        required = []
        if item["status"] == "CONFIGURE_INSTEAD":
            required.append("CONFIGURATION_AVAILABLE")
        elif item["evidence"]:
            required.append("COMMUNITY_AVAILABLE")
        if item.get("oca") and item["oca"]["status"] == "OCA_CANDIDATE":
            required.append("OCA_CANDIDATE")
        if item["status"] == "RETIRE_CANDIDATE":
            required.append("RETIRE_CANDIDATE")
        if gap:
            required.append("BUSINESS_PROCESS_CHANGE")
            if not item["evidence"]:
                required.append("CUSTOM_REPLACEMENT")
        if item["stored_data_review"]:
            required.append("DATA_REVIEW_REQUIRED")
        if private and target["edition"] == "enterprise":
            required.append("ENTERPRISE_REQUIRED")
        confirmed = all(graph["origins"].get(dep, {}).get("source") == "enterprise" for dep in private)
        if not required or private and not confirmed:
            required.append("UNVERIFIED")
        rows.append({"module": item["module"], "name": item["name"], "status": required[0],
                     "considerations": required, "private_dependencies": private, "functional_fit": "UNVERIFIED",
                     "evidence": item["evidence"] + item["source_references"],
                     "action": "Map private approvals, views, reports and historical records before any transition."
                     if gap else "Verify the proposed feature with an authorized owner."})
    for module, origin in graph["origins"].items():
        if module in seen or "enterprise" not in origin.values():
            continue
        rows.append({"module": module, "name": "Private module", "status": "ENTERPRISE_REQUIRED",
                     "considerations": ["DATA_REVIEW_REQUIRED", "BUSINESS_PROCESS_CHANGE"],
                     "action": "Review installed records, retained data and alternative process ownership.",
                     "functional_fit": "UNVERIFIED"})
    for side, snap in (("source", source), ("target", target)):
        if snap["edition"] == "enterprise" and not snap["coverage"].get("enterprise"):
            rows.append({"module": "*", "name": f"Missing {side} Enterprise evidence", "status": "UNVERIFIED",
                         "action": "Obtain authorized declarations and an installed-module inventory.",
                         "functional_fit": "UNVERIFIED"})
    return rows


def data_mappings(diffs, replacements):
    """Prepare review labels, including uncertain omissions. No transformations are executed."""
    rows = []
    for diff in diffs:
        if diff["kind"] not in {"field", "model", "xml", "security"} or diff["status"] == "UNCHANGED":
            continue
        xml = diff["kind"] in {"xml", "security"}
        if xml and diff["status"] not in {"REMOVED", "RENAME_CANDIDATE", "EDITION_RESTRICTED"}:
            continue
        changes = diff.get("changes", {})
        steps = [r for r in diff.get("implications", []) if r in _DATA_CHECKS]
        if xml:
            steps.append("EXTERNAL_ID_REVIEW")
        relation = changes.get("comodel", {})
        if (diff.get("model") == "ir.attachment" or "ir.attachment" in relation.values()
                or "attachment" in changes or "Binary" in changes.get("field_type", {}).values()):
            steps.append("ATTACHMENT_REVIEW")
        if diff["kind"] == "field" and diff["name"] == "active":
            steps.append("ARCHIVE_REVIEW")
        if diff["status"] == "REMOVED":
            steps.append("DATA_LOSS_RISK")
        if diff["status"] == "RENAME_CANDIDATE":
            steps.append("DATA_TRANSFORMATION_REVIEW")
        if "comodel" in changes and diff.get("before"):
            steps.append("RELATION_REMAPPING")
        if "selection" in changes and diff.get("before"):
            steps.append("SELECTION_MAPPING")
        if changes.get("required", {}).get("after") is True:
            steps.append("REQUIRED_VALUE_BACKFILL_REVIEW")
        if {"compute", "store"} & changes.keys():
            steps.append("RECOMPUTE_REVIEW")
        if {"company_dependent", "currency_field", "field_type", "related"} & changes.keys() and diff.get("before"):
            steps.append("DATA_TRANSFORMATION_REVIEW")
        if not steps and diff["status"] not in {"UNVERIFIED", "EDITION_RESTRICTED"}:
            continue
        steps = sorted(set(steps)) or ["MANUAL_VERIFICATION"]
        source_missing = not diff.get("before")
        target_missing = not diff.get("after")
        unknown = diff["status"] in {"UNVERIFIED", "EDITION_RESTRICTED", "RENAME_CANDIDATE"}
        model = diff.get("model")
        field = diff["name"] if diff["kind"] == "field" else None
        candidate = diff.get("candidate") if diff["status"] == "RENAME_CANDIDATE" else None
        checks = [_DATA_CHECKS.get(key, "Inspect both declarations and assess retention manually.") for key in steps]
        rows.append({"module": diff["module"], "name": diff["name"], "status": "UNVERIFIED" if unknown else "REVIEW",
                     "source_model": None if source_missing else model, "source_field": None if source_missing else field,
                     "target_model": None if target_missing else candidate if candidate and diff["kind"] == "model" else model,
                     "target_field": None if target_missing or not field else candidate or field,
                     "source_xmlid": diff["name"] if xml and not source_missing else None,
                     "target_xmlid": candidate or diff["name"] if xml and not target_missing else None,
                     "candidate": candidate, "transformation": steps, "validation": checks,
                     "reconciliation": "Check counts, nulls, IDs and balances by company, currency and archive state.",
                     "preservation_risk": "CRITICAL" if "DATA_LOSS_RISK" in steps else "HIGH" if unknown else "MEDIUM",
                     "missing_evidence": ["Actual records", "Approved mapping"] + (["Complete declarations"] if unknown else []),
                     "evidence": [r for r in (diff.get("before"), diff.get("after")) if r]})
    for feature in replacements:
        if feature.get("stored_data_review"):
            rows.append({"module": feature["module"], "name": feature["name"], "status": "REVIEW",
                         "source_model": None, "source_field": None, "target_model": None, "target_field": None,
                         "transformation": ["RETENTION_REVIEW"], "preservation_risk": "HIGH",
                         "validation": ["Review historical and archived records, attachments, external IDs and ownership."],
                         "reconciliation": "Match counts, company balances and attachment checksums with an authorized owner.",
                         "missing_evidence": ["Business retention approval", "Reconciled dataset"]})
    return rows

