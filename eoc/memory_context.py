"""Supplement a complete context without displacing any admitted source or rule."""

import re
from pathlib import Path

from .context import measure, private_like
from .memory_schema import SHA, error_signature
from .memory_search import search
from .platform_support import private
from .rules import read_json, safe_path


def _settings(project, request):
    config = {}
    path = safe_path(project, ".eoc/recall.json")
    if path.exists():
        info = path.stat()
        if (not path.is_file() or info.st_nlink != 1 or not private(path, info, 0o022) or info.st_size > 1024):
            raise ValueError("unsafe recall configuration")
        config = read_json(path.read_text(encoding="utf-8"))
        if (not isinstance(config, dict) or config.keys() - {"enabled", "limit", "budget"}
                or type(config.get("enabled")) is not bool):
            raise ValueError("expected a local recall configuration with boolean enabled")
    limit = request.memory_limit if request.memory_limit is not None else config.get("limit", 3)
    budget = request.memory_budget if request.memory_budget is not None else config.get("budget", 1000)
    if type(limit) is not int or not 1 <= limit <= 20:
        raise ValueError("memory count must be between 1 and 20")
    if type(budget) is not int or not 0 <= budget <= 100000:
        raise ValueError("memory budget must be between 0 and 100000")
    return bool(request.include_memory or request.memory_ids or config.get("enabled")), limit, budget


def _retrieve(root, project, request, packet, limit):
    from .memory_store import MemoryStore

    agent = packet.get("agent_selection", {}).get("primary")
    capabilities = packet.get("agent_capabilities", {})
    if (not request.memory_authorized or (request.agent and
            (not agent or capabilities.get("knowledge_read", {}).get("effective") != "ALLOWED"))):
        return "DENIED", [], []
    source = request.memory_source_read and (
        not request.agent or capabilities.get("source_read", {}).get("effective") == "ALLOWED"
    )
    store = MemoryStore(project, root=root, agent=agent, allow_source=source,
                        allow_organization=request.allow_organization, ledgers=request.memory_ledgers,
                        source_config=request.config if source else None,
                        revision=request.expected_revision if source else None)
    if not store.exists:
        return "UNINITIALIZED", [], []
    signatures = []
    for message in request.errors:
        # Never interpolate raw traceback material into results or retained context.
        text = message.strip()
        match = re.fullmatch(r"([\w.]+(?:Error|Exception)):\s*(.+)", text)
        if match:
            signatures.append(error_signature(match[2], match[1]))
        elif text:
            signatures.append(text if SHA.fullmatch(text) else error_signature(text))
    query = " ".join((request.query, *request.models, *request.modules, *request.files, *request.changed_files,
                      *signatures))
    result = search(
        store, query, version=request.version, edition=request.edition, agent=agent, task=request.task,
        stage=(request.workflow_contract or {}).get("stage", request.agent_stage),
        skills=tuple(skill["name"] for skill in packet.get("skills", ())),
        ids=request.memory_ids, limit=limit, explain=True,
    )
    return "OK", result["selected"], result["excluded"]


def _summary(row, project, request):
    """Only include referenced Phase 7 outcomes, bound to this project and target."""
    summary = {name: row[name] for name in ("id", "type", "title", "summary", "reasons", "freshness", "verification",
                                           "versions", "editions", "evidence", "gates", "limitations") if name in row}
    for ref in row["evidence"]:
        if ref["origin"] != "ledger" or not ref["path"].startswith("quality:"):
            continue
        from .quality_store import get_report

        report = get_report(project, fingerprint=ref["path"].removeprefix("quality:"))
        if not report:
            raise ValueError("missing quality evidence")
        scope = report["scope"]
        if (scope["version"], scope["edition"]) != (request.version, request.edition):
            raise ValueError("different quality target")
        summary.setdefault("historical_quality", []).append({
            "fingerprint": report["fingerprint"], "status": report["status"],
            "gates": sorted({item["gate_id"] for item in report["results"]}),
        })
    if private_like(summary):
        raise ValueError("restricted data")
    return summary


def _fit(packet, request, baseline, budget):
    # Both counters are included in the rendered bytes. Re-measure digit changes.
    panel = packet["memory"]
    for _ in range(6):
        measured = measure(packet, request.format)
        delta, remaining = measured - baseline, request.budget - measured
        if (delta, remaining) == (panel["estimated_units"], panel["remaining_budget"]):
            return delta <= budget and remaining >= 0
        panel.update(estimated_units=delta, remaining_budget=remaining)
    return False


def supplement(root, request, packet):
    """Return a bounded diagnostics sidecar even when the panel itself cannot fit."""
    project = Path(request.project or root).resolve(strict=True)
    enabled, limit, budget = _settings(project, request)
    if not enabled:
        return {}
    baseline = packet["estimated_units"]
    try:
        status, selected, excluded = _retrieve(root, project, request, packet, limit)
    except (ValueError, OSError, KeyError):
        # A missing or invalid optional index must not suppress mandatory context.
        status, selected, excluded = "UNAVAILABLE", [], []
    panel = packet["memory"] = {
        "trust": "UNTRUSTED_DATA", "status": status, "estimated_units": 0,
        "remaining_budget": request.budget - baseline, "selected": [], "excluded": [],
        "omitted_exclusions": len(excluded),
    }
    seen = set()
    for row in selected:
        key = (" ".join(row["summary"].casefold().split()), row["type"])
        if key in seen:
            excluded.append({"id": row["id"], "reasons": ["duplicate summary"]})
            continue
        try:
            entry = _summary(row, project, request)
        except (ValueError, OSError, KeyError):
            excluded.append({"id": row["id"], "reasons": ["restricted or incompatible evidence"]})
            continue
        panel["selected"].append(entry)
        if _fit(packet, request, baseline, budget):
            seen.add(key)
        else:
            panel["selected"].pop()
            excluded.append({"id": row["id"], "reasons": ["memory or context budget"]})
    panel["omitted_exclusions"] = len(excluded)
    for row in excluded[:limit]:
        panel["excluded"].append(row)
        panel["omitted_exclusions"] -= 1
        if not _fit(packet, request, baseline, budget):
            panel["excluded"].pop()
            panel["omitted_exclusions"] += 1
    if not _fit(packet, request, baseline, budget):
        del packet["memory"]
        packet["estimated_units"] = baseline
        excluded.extend({"id": row["id"], "reasons": ["memory or context budget"]} for row in panel["selected"])
        panel.update(status="OMITTED_BUDGET", selected=[], estimated_units=0, remaining_budget=request.budget - baseline)
    return {**panel, "selected": [item["id"] for item in panel["selected"]],
            "excluded": excluded[:limit], "omitted_exclusions": max(0, len(excluded) - limit)}
