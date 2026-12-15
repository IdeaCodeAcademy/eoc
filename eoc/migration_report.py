"""Read-only, offline presentation of migration evidence. Source data is never executable."""

import base64
import csv
import hashlib
import io
import json
from html import escape

from .distribution import resource_root
from .mcp_contract import redact

SECTIONS = {"risks": "Risk register", "replacements": "Features and gaps", "edition": "Edition transition",
            "paths": "Migration paths", "plan": "Work packages", "differences": "Declaration changes",
            "mappings": "Data mapping", "regression": "Test checklist", "quality": "Addon checks",
            "handoffs": "Review teams", "knowledge": "Knowledge leads"}


def safe(value):
    """Redact in separate records so large projects stay within the MCP per-message traversal limit."""
    if isinstance(value, list):
        return [redact(row) for row in value]
    if isinstance(value, dict):
        return {k: safe(v) for k, v in value.items()}
    return redact(value)


def records(data, audience):
    risks = {item["module"]: item["risk"] for item in data["risks"]}
    result = {}
    sections = dict(SECTIONS)
    if audience == "management":
        for excluded in ("differences", "quality", "knowledge", "regression", "mappings"):
            sections.pop(excluded)
    else:
        sections = {"differences": SECTIONS["differences"], **sections}
    for key, label in sections.items():
        result[label] = data.get(key, [])
    result["Effort by category"] = data["estimate"]["categories"]
    result["Dependency blockers"] = data["dependencies"]["blocking"]
    result["Dependencies"] = [{"module": k, "name": k, "requires": deps,
                                "required_by": data["dependencies"]["reverse"].get(k, []),
                                "status": "BLOCKED" if k in data["dependencies"]["blocked"] else "REVIEW"}
                               for k, deps in data["dependencies"]["direct"].items()]
    result["Source coverage"] = [{"name": key, **data[key]} for key in ("source", "target")]
    result["Decisions"] = [{"name": row, "status": "OPEN"} for row in data["decisions"]]
    for category, rows in result.items():
        for row in rows:
            module = row.get("module", "")
            risk = row.get("risk") or row.get("edition_risk") or risks.get(module, "")
            status = row.get("status") or row.get("confidence") or "REVIEW"
            name = row.get("name") or row.get("category") or module or category
            if category == SECTIONS["risks"]:
                name = ", ".join(row["features"]) or " · ".join(
                    factor["factor"].replace("_", " ").title() for factor in row["factors"][:3])
                status = row["confidence"] + " CONFIDENCE"
            if category == SECTIONS["paths"]:
                name = f"Path {name} · {row['decision']}"
            title = " · ".join(str(x) for x in (row.get("kind"), row.get("model"), name) if x)
            yield [category, module, title, status, risk, row]


def _cell(text):
    if isinstance(text, str) and text.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + text
    return text


def _table(data, audience):
    stream = io.StringIO(newline="")
    writer = csv.writer(stream)
    writer.writerow(["section", "module", "item", "status", "risk", "evidence_json"])
    for *cols, row in records(data, audience):
        writer.writerow([*map(_cell, cols), json.dumps(row, ensure_ascii=False, sort_keys=True)])
    return stream.getvalue()


def _label(endpoint):
    return f'{endpoint["version"]} {endpoint["edition"].title()}'


def _markdown(data, audience):
    lines = [f"# {_label(data['source'])} → {_label(data['target'])}", "",
             f"{audience.title()} report · {data['status']} · Runtime NOT RUN · Production BLOCKED", "",
             "Synthetic assumptions included." if data.get("synthetic") else "Static source observations.", "",
             data["recommendation"], "", "## Conditional estimate", "",
             "    " + json.dumps(data["estimate"], ensure_ascii=False, sort_keys=True), ""]
    group = ""
    for label, _, title, status, _, row in records(data, audience):
        if group != label:
            lines.extend(["## " + label, ""])
            group = label
        # Indented JSON remains text even when it contains Markdown, tags or fence delimiters.
        text = json.dumps({"item": title, "status": status, "details": row}, ensure_ascii=False, sort_keys=True)
        lines.extend(["    " + text.replace("<", "\\u003c").replace(">", "\\u003e"), ""])
    return "\n".join(lines)


def _html(data, audience):
    assets = resource_root() / "templates"
    template = (assets / "migration-report.html").read_text(encoding="utf-8")
    script = (assets / "migration-report.js").read_text(encoding="utf-8")
    key = base64.b64encode(hashlib.sha256(script.encode()).digest()).decode()
    left, right = (_label(data[k]) for k in ("source", "target"))
    report = {"items": list(records(data, audience)), "name": data["name"], "audience": audience,
              **{k: data[k] for k in ("estimate", "risk_distribution", "recommendation", "synthetic",
                                      "decisions", "counts", "vendor", "status")}}
    report["blocks"] = len(data["dependencies"]["blocking"])
    report["scope"] = data["dependencies"]["roots"]
    report["sources"] = {side: {k: data[side].get(k) for k in ("revision", "coverage", "file_count", "id")}
                         for side in ("source", "target")}
    encoded = json.dumps(report, ensure_ascii=True, sort_keys=True, allow_nan=False, separators=(",", ":"))
    encoded = encoded.replace("&", "\\u0026").replace("<", "\\u003c").replace(">", "\\u003e")
    return (template.replace("{{HASH}}", key).replace("{{SCRIPT}}", script)
            .replace("{{TITLE}}", escape(f"{left} → {right}"))
            .replace("{{AUDIENCE}}", audience.title()).replace("{{DATA}}", encoded))


def render(report, fmt="json", audience="technical"):
    if audience not in ("management", "technical"):
        raise ValueError("Select a report audience.")
    if audience == "management":
        report = {k: v for k, v in report.items() if k not in {
            "differences", "quality", "mappings", "knowledge", "regression"
        }}
    data = safe(report)
    if fmt == "json":
        return json.dumps(data, sort_keys=True, ensure_ascii=False, indent=2, allow_nan=False)
    return {"html": _html, "markdown": _markdown, "csv": _table}[fmt](data, audience)
