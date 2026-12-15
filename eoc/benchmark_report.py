"""Participant-neutral inventory and observed operator results only."""

import base64
import csv
import hashlib
import io
import json

from .distribution import resource_root


def html(data):
    templates = resource_root() / "templates"
    page = (templates / "benchmark.html").read_text(encoding="utf-8")
    source = (templates / "benchmark.js").read_text(encoding="utf-8")
    checksum = base64.b64encode(hashlib.sha256(source.encode()).digest()).decode()
    encoded = json.dumps(data, ensure_ascii=True, separators=(",", ":"), allow_nan=False)
    encoded = encoded.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    return page.replace("{{HASH}}", checksum).replace("{{SCRIPT}}", source).replace("{{DATA}}", encoded)


def _cell(value):
    text = "" if value is None else str(value)
    return "'" + text if text.lstrip().startswith(("=", "+", "-", "@")) else text


def csv_report(data):
    buf = io.StringIO(newline="")
    writer = csv.writer(buf)
    writer.writerow(("scope", "id", "title", "category", "difficulty", "version", "split", "status", "score", "evidence"))
    for key, records in (("inventory", data["tasks"]), ("synthetic", data["calibration"].get("cases", [])),
                         ("runtime_reference", data["runtime"].get("rows", [])),
                         ("isolation", data["isolation"].get("rows", []))):
        for row in records:
            writer.writerow(map(_cell, [key, row.get("id", row.get("task_id")),
                                       *[row.get(k) for k in ("title", "category", "difficulty", "version", "split")],
                                       row.get("status", "NOT_RUN"), row.get("score"),
                                       json.dumps(row, sort_keys=True, ensure_ascii=False)]))
    writer.writerow(("native_comparison", "", "", "", "", "", "", "NOT_RUN", "", ""))
    return buf.getvalue()

