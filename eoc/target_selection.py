"""Build target-specific catalog views without mutating registrations or importing project code."""

import re
from dataclasses import replace

from .rules import MANDATORY, valid_series

# Only the reviewed series may reuse the shared analytical procedures. An interval
# alone never asserts a technical fact or admits a newly introduced series.
BASELINE = "20.0"
REVIEWED = frozenset({"16.0", "17.0", "18.0", "19.0"})
NON_PORTABLE = frozenset({"odoo-module-scaffolding"})
CANONICAL_ONLY = frozenset({"EOC-V20-001"})
MODEL = ("create a model", "create an odoo model", "မော်ဒယ် ဖန်တီးပါ")
VIEWS = ("create an xml view", "xml view ဖန်တီးပါ")
REGISTER = ("asset register", "ပိုင်ဆိုင်မှုစာရင်း", "ပိုင်ဆိုင်မှု စာရင်း")
INTENTS = {
    "odoo-orm": MODEL, "odoo-xml-views": VIEWS, "odoo-module-architecture": REGISTER,
    "odoo-backend-developer": MODEL, "odoo-frontend-developer": VIEWS, "odoo-architect": REGISTER,
}

# These are discovery questions, never inherited implementation claims.
CONCEPTS = {
    "EOC-KB-ENT-001": "Which licensed sources and installed modules can the operator verify?",
    "EOC-KB-PUR-002": "Who can approve at, above and below the threshold in each company and currency?",
    "EOC-KB-PUR-001": "Which order, receipt and bill transitions are required by the acceptance criteria?",
    "EOC-KB-TX-001": "What must remain consistent if a later operation fails?",
    "EOC-KB-SEC-001": "Which roles need each operation, and which negative cases exercise denied access?",
    "EOC-KB-SEC-002": "Who owns each record, and how should visibility change with active companies?",
    "EOC-KB-BE-001": "Which model should enforce each allowed transition across every entry point?",
    "EOC-KB-ARC-001": "Which installed addon owns each dependency and which data must load first?",
    "EOC-KB-FE-001": "Which parent view, action, target model and inheritance anchor can be verified?",
    "EOC-KB-TEST-001": "Which isolated positive and negative cases establish the acceptance criteria?",
}


def _parts(value):
    if not valid_series(value):
        raise ValueError("Expected an exact series in the scope of a rule.")
    return tuple(map(int, value.split(".")))


def applies(scope, version, edition):
    """Match an inclusive numeric range and explicit exclusions for an approved rule policy."""
    low, high = scope.get("minimum"), scope.get("maximum")
    editions = scope.get("editions", ["community", "enterprise"])
    omit = scope.get("exclude_versions", [])
    if (not isinstance(omit, list) or not all(map(valid_series, omit)) or not isinstance(editions, list)
            or not editions or any(item not in ("community", "enterprise") for item in editions)):
        raise ValueError("Invalid edition or version exclusions in rule scope.")
    minimum = _parts(low) if "minimum" in scope else None
    maximum = _parts(high) if "maximum" in scope else None
    if minimum and maximum and minimum > maximum:
        raise ValueError("The rule range is reversed.")
    if version is None or edition is None:
        raise ValueError("Scoped overrides require exact version and edition.")
    series = _parts(version)
    return (edition in editions and version not in omit and (not minimum or series >= minimum)
            and (not maximum or series <= maximum))


def apply_policy(catalog, criteria, selected):
    """Scope explicit additions and advisory exclusions. Never weaken mandatory constraints."""
    rules = {rule.id: rule for rule in catalog.rules}
    decisions = {}
    allowed = {"id", "minimum", "maximum", "action", "editions", "exclude_versions"}
    for layer in ("organization", "project"):
        for row in getattr(criteria, layer):
            if (not isinstance(row, dict) or row.keys() - allowed or not isinstance(row.get("id"), str)
                    or row["id"] not in rules or row.get("action") not in ("require", "exclude")):
                raise ValueError(f"Invalid {layer} rule override.")
            if not applies(row, criteria.version, criteria.edition):
                continue
            rule = rules[row["id"]]
            if not rule.active or not rule.applies(criteria.version, criteria.edition):
                raise ValueError(f"Incompatible {layer} rule {rule.id}.")
            if decisions.setdefault(rule.id, row["action"]) != row["action"]:
                raise ValueError(f"Contradictory rule overrides for {rule.id}.")
            if row["action"] == "exclude":
                if rule.metadata["enforcement"] in MANDATORY or rule.id in criteria.ids:
                    raise ValueError(f"Cannot exclude mandatory or explicitly required rule {rule.id}.")
                selected.pop(rule.id, None)
            else:
                selected.setdefault(rule.id, []).append(f"required by {layer} policy")
    return decisions


def _links(version, edition, kind):
    """Map verified facts to exact target references. Omitted edition means Community guidance only."""
    from .versions import facts

    links = {}
    target = edition or "community"
    for fact in facts(version, target):
        if (version not in fact["versions"] or target not in fact["editions"]
                or fact["status"] not in ("STATIC_VERIFIED", "FULLY_VERIFIED")):
            continue
        for key in fact[kind]:
            links.setdefault(key, []).append(fact)
    return links


def _locator(fact):
    return f"https://github.com/odoo/odoo/blob/{fact['revision']}/{fact['path']}#L{fact['line']}"


def _citation(fact):
    return f"{fact['id']} · {fact['summary']} [{fact['symbol']}]({_locator(fact)})"


def _edition_scope(editions, edition):
    # A projection carrying Community references must never be reused as Enterprise evidence.
    return [target for target in editions if target == (edition or "community")]


def revision_mismatch(version, revision):
    """A selected project checkout with a different revision cannot inherit a sampled API."""
    if not revision or version not in REVIEWED | {BASELINE}:
        return False
    from .versions import profile

    return revision.casefold() != profile(version)["revision"]


def context_facts(version, edition, query, revision):
    """Select a bounded set of exact claims before packing optional documents."""
    from .versions import facts

    if revision_mismatch(version, revision):
        return [], ["The Community revision differs. Pinned examples are historical. Revalidate before use."]
    if version not in REVIEWED or edition != "community":
        return [], []
    text = query.casefold()
    topics = ()
    for terms, subjects in (
        (REGISTER, ("security.access", "security.company", "views.list")),
        ((*VIEWS, "xml view", "view inheritance"), ("views.list", "views.modifiers")),
        ((*MODEL, "orm"), ("models.declaration", "orm.create")),
        (("access", "security", "acl"), ("security.access", "security.company")),
    ):
        if any(term in text for term in terms):
            topics = subjects
            break
    by_subject = {f["subject"]: f for f in facts(version, edition)
                  if f["status"] in ("STATIC_VERIFIED", "FULLY_VERIFIED")}
    keys = ("id", "summary", "revision", "path", "line", "symbol", "status")
    rows = [{k: by_subject[t][k] for k in keys} for t in topics if t in by_subject]
    return rows, [f"Missing evidence for {t} on Odoo {version}." for t in topics if t not in by_subject]


def rules_for(catalog, version, edition, *, revision=None):
    """Keep universal requirements, project reviewed principles and attach exact target facts."""
    stale = revision_mismatch(version, revision)
    if (version is None or version == BASELINE and not stale and edition != "enterprise"
            or not any(rule.id in CANONICAL_ONLY for rule in catalog.rules)):
        return catalog
    links = _links(version, edition, "rules") if version in REVIEWED and not stale else {}
    rows = []
    for rule in catalog.rules:
        meta = rule.metadata
        common = meta["versions"] == ["*"]
        if ((rule.id in CANONICAL_ONLY and version != BASELINE)
                or not common and (version not in REVIEWED | {BASELINE} or meta["versions"] != [BASELINE])):
            rows.append(rule)
            continue
        facts = links.get(rule.id, [])
        sources = [{"url": _locator(f), "version": version, "revision": f["revision"],
                    "path": f["path"], "symbol": f["symbol"]} for f in facts]
        if common and all(not s.get("version") for s in meta.get("sources", ())):
            rows.append(rule)
            continue
        if common:
            body = rule.body.split("## Source references")[0].strip()
        else:
            body = (f"{meta['enforcement']} · {meta['title']}. Verify the exact target implementation "
                    "and test the affected behavior before relying on it.")
        if facts:
            body += "\n\n" + _citation(facts[0])
        if stale:
            body += "\n\nThe Community checkout differs from the pin. Recheck this requirement against its source."
        rows.append(replace(rule, body=body, path="versions/facts.json" if facts else "versions/README.md",
                            metadata={**meta, "versions": [version], "sources": sources,
                                      "editions": _edition_scope(meta["editions"], edition),
                                      "related": [i for i in meta.get("related", []) if i not in CANONICAL_ONLY],
                                      "evidence": "PARTIALLY_VERIFIED" if facts else "UNVERIFIED",
                                      **({"freshness": "STALE"} if stale else {}),
                                      "fact_ids": [f["id"] for f in facts]}))
    return replace(catalog, rules=tuple(rows))


def _document(doc, version, facts, date):
    meta = doc.metadata
    refs, claims = [], []
    for fact in facts:
        refs.append({"source": "odoo-community", "id": fact["id"], "revision": fact["revision"],
                     "version": version, "edition": "community", "symbol": fact["symbol"],
                     "path": fact["path"], "lines": [fact["line"], fact["line"]], "url": _locator(fact),
                     "verified_on": date, "method": fact["method"]})
        claims.append({"id": fact["id"], "status": "VERIFIED", "text": fact["summary"], "sources": [fact["id"]]})
    if not facts:
        claims.append({"id": "question", "text": CONCEPTS[doc.id], "status": "UNVERIFIED", "sources": []})
    notes = ["Static, revision-specific observations only."] if facts else ["Conceptual guidance only."]
    missing = [] if facts else [f"{doc.id} lacks implementation evidence for {version}. Inspect the target sources."]
    body = "\n".join(_citation(fact) for fact in facts) if facts else CONCEPTS[doc.id]
    models = {f["value"] for f in facts if f["subject"] in ("models.declaration", "security.model")}
    methods = {f["symbol"] for f in facts if f["category"] == "orm" and f["value"] is not False}
    fields = {f["symbol"] for f in facts if f["subject"] in ("security.domain", "fields.compute")}
    projected = {k: meta[k] for k in ("id", "title", "category", "topic", "editions", "knowledge_type")}
    projected.update(versions=[version], claims=claims, source_references=refs, related_knowledge=[], relationships=[],
                     related_rules=sorted({i for f in facts for i in f["rules"] if i not in CANONICAL_ONLY}),
                     keywords=[f["subject"] for f in facts], aliases=[], limitations=notes, missing_evidence=missing,
                     verification_status="PARTIALLY_VERIFIED" if facts else "UNVERIFIED",
                     modules=sorted({f["path"].split("/")[1] for f in facts if f["path"].startswith("addons/")}),
                     models=sorted(models), methods=sorted(methods), fields=sorted(fields),
                     fact_ids=[f["id"] for f in facts])
    return replace(doc, body=body + "\n", metadata=projected,
                   path="versions/facts.json" if facts else "versions/README.md")


def _historical_document(doc, version, pin):
    """Keep an auditable stale record, withholding examples for a mismatched checkout."""
    warning = f"{doc.id} needs revalidation for Odoo {version}. Historical Community pin {pin}."
    question = CONCEPTS.get(doc.id, "What does the current checkout establish for this topic?")
    meta = {k: doc.metadata[k] for k in ("id", "title", "category", "topic", "editions", "knowledge_type")}
    meta.update(versions=[version], claims=[{"id": "question", "status": "UNVERIFIED", "text": question, "sources": []}],
                source_references=[{"source": "odoo-community", "id": "historical", "revision": pin}],
                verification_status="UNVERIFIED", missing_evidence=[warning], limitations=[warning],
                related_rules=[], related_knowledge=[], relationships=[], keywords=[], aliases=[],
                modules=[], methods=[], models=[], fields=[], fact_ids=[])
    return replace(doc, path="versions/README.md", body=f"{warning}\n{question}\n", metadata=meta)


def knowledge_for(catalog, version, edition, *, revision=None):
    """Project the canonical topic IDs onto a separate, target-bound set of claims."""
    stale = revision_mismatch(version, revision)
    if (version is None or version == BASELINE and not stale and edition != "enterprise" or "odoo-community" not in catalog.sources
            or catalog.sources["odoo-community"]["version"] != BASELINE):
        return catalog
    from .versions import source

    pin = source(version) if version in REVIEWED or stale else {}
    links = _links(version, edition, "knowledge") if pin else {}
    docs = tuple(_document(doc, version, links.get(doc.id, ()), pin.get("date")) for doc in catalog.documents
                 if pin and (doc.id in CONCEPTS or doc.id in links) and doc.applies(None, edition))
    if version == BASELINE and edition == "enterprise":
        docs = tuple(doc for doc in catalog.documents if doc.applies(version, edition))
    if stale:
        originals = catalog.documents if version == BASELINE else docs
        docs = tuple(_historical_document(doc, version, pin["revision"]) if doc.metadata["source_references"] else doc
                     for doc in originals if doc.applies(None, edition))
        links = {}
    scoped = {"odoo-community": {**catalog.sources["odoo-community"], "version": version,
                                  "revision": revision if stale else pin.get("revision")}}
    ids = {doc.id for doc in docs}
    coverage = {}
    for topic, entry in catalog.coverage.items():
        covered = sorted(ids.intersection(entry.get("documents", [])))
        backed = sorted(key for key in covered if key in links)
        coverage[topic] = {
            "status": "partial" if backed else "blocked", "documents": covered, "source_backed": backed,
            "reason": (f"Static observations for {version} at {pin['revision']}." if backed
                       else f"No compatible implementation evidence for {version} and this edition."),
        }
    return replace(catalog, documents=docs, sources=scoped, edges={doc.id: () for doc in docs}, coverage=coverage)


def _guidance(row, version, links, verified_topics):
    linked = row["knowledge"]
    return {"target_facts": [_citation(f) for f in links[:3]], "fact_ids": [f["id"] for f in links],
            "missing_knowledge": [key for key in linked if key not in verified_topics],
            "rules": [key for key in row["rules"] if key not in CANONICAL_ONLY],
            "guide_series": version}


def skills_for(catalog, version, edition, *, revision=None):
    """Retain canonical fingerprints for lazy loading. Never broaden project extensions."""
    canonical = catalog.skills.get("odoo-source-discovery")
    stale = revision_mismatch(version, revision)
    guide = version in REVIEWED or stale or version == BASELINE and edition == "enterprise"
    if not guide or not canonical or canonical.metadata.get("guide_series"):
        return catalog
    links = {} if stale else _links(version, edition, "skills")
    knowledge = {} if stale else _links(version, edition, "knowledge")
    rows = {}
    for name, skill in catalog.skills.items():
        meta = skill.metadata
        if skill.trust != "canonical" or meta["versions"] != [BASELINE]:
            rows[name] = skill
            continue
        if name in NON_PORTABLE:
            rows[name] = replace(skill, metadata={**meta, "versions": [], "evidence": [], "resources": []})
            continue
        facts = links.get(name, links.get(skill.id, []))
        row = {**meta, **_guidance(meta, version, facts, knowledge), "versions": [version],
               "editions": _edition_scope(meta["editions"], edition),
               **({"freshness": "STALE"} if stale else {}),
               "triggers": [s for s in meta["triggers"] if "ir.access.csv" not in s],
               "resources": [], "evidence": [{"kind": "source", "reference": _locator(f)} for f in facts],
               "optional_dependencies": [n for n in meta["optional_dependencies"] if n not in NON_PORTABLE]}
        rows[name] = replace(skill, metadata=row)
    return replace(catalog, skills=rows)


def agents_for(catalog, version, edition, *, revision=None):
    canonical = catalog.agents.get("odoo-source-researcher")
    stale = revision_mismatch(version, revision)
    guide = version in REVIEWED or stale or version == BASELINE and edition == "enterprise"
    if not guide or not canonical or canonical.metadata.get("guide_series"):
        return catalog
    knowledge = {} if stale else _links(version, edition, "knowledge")
    rows = {}
    for name, agent in catalog.agents.items():
        meta = agent.metadata
        if agent.trust != "canonical" or meta["supported_versions"] != [BASELINE]:
            rows[name] = agent
            continue
        by_id = {f["id"]: f for key in meta["knowledge"] for f in knowledge.get(key, ())}
        row = {**meta, **_guidance(meta, version, list(by_id.values()), knowledge), "supported_versions": [version],
               "supported_editions": _edition_scope(meta["supported_editions"], edition),
               **({"freshness": "STALE"} if stale else {}),
               "optional_skills": [n for n in meta["optional_skills"] if n not in NON_PORTABLE]}
        rows[name] = replace(agent, metadata=row)
    return replace(catalog, agents=rows, skills=skills_for(catalog.skills, version, edition, revision=revision))


def scoped_body(meta, text, *, references=True):
    """Use the reviewed shared procedure sections after checking the canonical file hash."""
    if "guide_series" not in meta:
        return text
    procedure = text.partition("## References")[0].strip()
    # Canonical examples include inline statements tied to a different checkout.
    procedure = re.sub(r"^## Example\b.*?(?=^## |\Z)", "", procedure, flags=re.MULTILINE | re.DOTALL).strip()
    procedure = re.sub(
        r"\. (?:The public |The pinned Community |For (?:Purchase receipts|amount approval|PO approval), "
        r"|In the pinned purchase flow, |A static `purchase_order_form`).*$",
        ".", procedure, flags=re.MULTILINE,
    )
    if meta.get("name") == "odoo-access-rights":
        procedure = (
            "# Review access declarations\n\nInspect the target loader, manifest and group references. "
            "Map create, read, write and deletion to roles. Check company domains separately. Exercise "
            "permitted and denied operations using isolated users before assessing effective access."
        )
    elif meta.get("name") == "odoo-module-architecture":
        procedure = procedure.replace(", as in the public `purchase_stock` dependency boundary", "")
        procedure = re.sub("^4\\. Verify access data.*$", "4. Verify security files against the target loader.",
                           procedure, flags=re.MULTILINE)
    elif meta.get("name") == "odoo-record-rules":
        procedure = procedure.replace("group-less restrictions and group-bound grants", "global and group-specific rules")
    elif meta.get("name") == "odoo-assets":
        procedure = procedure.replace("manifest or `ir.asset` declarations", "asset declarations")
    if re.search(r"\b20\.0\b|EOC-V20-|ir\.access\.csv|/blob/[0-9a-f]{40}/|_approval_allowed|purchase_stock", procedure):
        raise ValueError("Procedure contains out-of-scope instructions. Review the target-specific guidance.")
    note = f"Analysis guide for Odoo {meta['guide_series']}. Verify the project revision and runtime separately."
    return "\n\n".join([procedure, note, *(meta["target_facts"] if references else [])]) + "\n"


def guidance_gaps(meta):
    if "guide_series" not in meta:
        return []
    gaps = [f"Check the target checkout and runtime for Odoo {meta['guide_series']} before implementation."]
    if meta.get("freshness") == "STALE":
        gaps.append("The Community checkout differs from the pin. Implementation examples were withheld.")
    if meta["missing_knowledge"]:
        gaps.append("No exact implementation evidence for " + ", ".join(meta["missing_knowledge"]) + ".")
    return gaps


def matrix(root, version, edition="community", *, revision=None):
    """Report every registered ID. Selection eligibility does not confer implementation support."""
    from .agents import load_agent_registry
    from .knowledge import load_knowledge
    from .rules import load_catalog

    rules = rules_for(load_catalog(root), version, edition, revision=revision)
    canonical = load_knowledge(root)
    projected = knowledge_for(canonical, version, edition, revision=revision)
    agents = agents_for(load_agent_registry(root), version, edition, revision=revision)
    docs = {doc.id: doc for doc in projected.documents}

    def status(item):
        if item is None or not item.applies(version, edition):
            return "EXCLUDED"
        if item.metadata.get("guide_series"):
            return "GUIDE_ONLY"
        return "APPLICABLE"

    return {
        "rules": {r.id: status(r) if r.active else "EXCLUDED" for r in rules.rules},
        "knowledge": {doc.id: (projected.verification(docs[doc.id], version, edition)
                               if status(docs.get(doc.id)) != "EXCLUDED" else "EXCLUDED")
                      for doc in canonical.documents},
        "skills": {name: status(skill) for name, skill in agents.skills.skills.items()},
        "agents": {name: status(actor) for name, actor in agents.agents.items()},
    }
