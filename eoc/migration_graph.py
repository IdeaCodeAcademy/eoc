"""Cycle-safe, scope-bound manifest dependencies. No module installation is inferred."""

import re
from collections import defaultdict, deque
from graphlib import TopologicalSorter

from .source_index import _cycle_paths


def inventory(snapshot):
    """Use the snapshot's selected manifest, retaining Phase 3 external dependencies."""
    details = {}
    for row in snapshot["rows"]:
        if row["kind"] == "module":
            details.setdefault(row["module"], row)
    modules = {}
    for key, item in sorted(snapshot["modules"].items()):
        row = details.get(key, {})
        traits = row.get("traits", {})
        modules[key] = {
            "origin": item.get("origin") or row.get("evidence", {}).get("origin") or "unknown",
            "depends": sorted(set(item.get("depends", traits.get("depends", row.get("depends", []))))),
            "external": item.get("external_dependencies") or row.get("external_dependencies")
            or traits.get("external_dependencies", {}),
            "installable": item.get("installable", traits.get("installable", row.get("installable"))),
            "incomplete": bool(row.get("unresolved", {}).get("depends") or item.get("ambiguous")
                               or "depends" in traits.get("dynamic", [])),
        }
    return modules


def _reach(edges, start):
    visited, queue = set(), deque(edges.get(start, []))
    while queue:
        node = queue.popleft()
        if node not in visited and node != start:
            visited.add(node)
            queue.extend(edges.get(node, []))
    return sorted(visited)


def _reverse(edges):
    reverse = defaultdict(list)
    for node, deps in edges.items():
        reverse.setdefault(node, [])
        for dep in deps:
            reverse[dep].append(node)
    return {name: sorted(v) for name, v in sorted(reverse.items())}


def _waves(edges, blocked):
    sorter = TopologicalSorter({k: v for k, v in edges.items() if k not in blocked})
    sorter.prepare()
    groups = []
    while sorter.is_active():
        ready = sorted(sorter.get_ready())
        groups.append(ready)
        sorter.done(*ready)
    return groups


def _diagram(edges, blocked):
    # Never interpolate untrusted graph identifiers into Mermaid instructions.
    ids = {name: f"n{i}" for i, name in enumerate(sorted(edges))}
    lines = ["flowchart TD"]
    for name, key in ids.items():
        label = re.sub("[^A-Za-z0-9_.-]", "_", name)[:128]
        lines.append(f'    {key}["{label}{" (blocked)" if name in blocked else ""}"]')
    for name, deps in sorted(edges.items()):
        lines.extend(f"    {ids[name]} --> {ids[dep]}" for dep in deps)
    return "\n".join(lines)


def dependencies(source, target, options=None):
    """Combine selected target declarations with the source requirements of addons to port."""
    options = options or {}
    old, new = inventory(source), inventory(target)
    custom = {key for key, item in old.items() if item["origin"] == "custom"}
    roots = set(options.get("modules") or custom or old)
    roots.update(f["module"] for f in options.get("features", ()))
    external = options.get("services", {})
    direct, origins, blockers, requirements = {}, {}, [], []
    pending = deque(sorted(roots))
    while pending:
        name = pending.popleft()
        if name in direct:
            continue
        before, after = old.get(name), new.get(name)
        # A carried customization has to satisfy its own references, even if
        # a standard addon has the same technical name on the target.
        carried = name in custom
        active = before if carried else after or before
        reasons = []
        if carried and after and after["origin"] != "custom":
            reasons.append(("NAME_COLLISION", "Review target addon provenance before porting the customization."))
        if not carried and not after:
            if before and before["origin"] == "enterprise" and target["edition"] == "community":
                reasons.append(("EDITION_RESTRICTED", "A source Enterprise dependency needs a replacement."))
            else:
                missing = target["coverage"].get("complete") and before and before["origin"] == "community"
                reasons.append(("MISSING" if missing else "UNVERIFIED", "Target manifest unavailable in the snapshot."))
        if active and active["origin"] == "enterprise" and target["edition"] != "enterprise" and after:
            reasons.append(("EDITION_RESTRICTED", "Enterprise dependency conflicts with the target edition."))
        if active and active["installable"] is False:
            reasons.append(("NOT_INSTALLABLE", "Selected manifest explicitly disables installation."))
        if active and active["incomplete"]:
            reasons.append(("UNVERIFIED", "Resolve dynamic or ambiguous dependency declarations."))
        for status, reason in reasons:
            blockers.append({"module": name, "status": status, "reason": reason})
        origins[name] = {"source": before["origin"] if before else None, "target": after["origin"] if after else None,
                         "basis": "custom_port" if carried else "target" if after else "source_only"}
        direct[name] = active["depends"] if active else []
        pending.extend(direct[name])
        for kind, deps in {**(active or {}).get("external", {}), "service": external.get(name, [])}.items():
            requirements.extend({"module": name, "type": kind, "name": dep, "status": "UNVERIFIED"}
                                for dep in sorted(set(deps)))

    reverse = _reverse(direct)
    cycles = _cycle_paths(direct)
    blocked = {b["module"] for b in blockers}
    for cycle in cycles:
        for node in cycle[:-1]:
            if node not in blocked:
                blockers.append({"module": node, "status": "CYCLE", "reason": "Resolve circular dependencies first."})
            blocked.add(node)
    # Propagate failures to dependants without losing independently plannable modules.
    pending = deque(sorted(blocked))
    while pending:
        for node in reverse[pending.popleft()]:
            if node not in blocked:
                blocked.add(node)
                pending.append(node)
    waves = _waves(direct, blocked)
    # Preserve the source dependants outside the chosen scope for retirement review.
    previous = {name: row["depends"] for name, row in old.items()}
    inbound = _reverse(previous)
    return {
        "roots": sorted(roots), "direct": direct, "reverse": reverse,
        "source": {k: previous.get(k) for k in direct},
        "target": {k: new[k]["depends"] if k in new else None for k in direct},
        "transitive": {k: _reach(direct, k) for k in sorted(roots)},
        "impact": {k: _reach(inbound, k) for k in sorted(roots)},
        "origins": origins, "external": requirements,
        "cycles": cycles, "blocking": blockers, "blocked": sorted(blocked),
        "order": [key for wave in waves for key in wave], "parallel": waves,
        "mermaid": _diagram(direct, blocked),
        "scope": "Edges point to requirements. Parallel groups are dependency-ready candidates subject to review.",
    }

