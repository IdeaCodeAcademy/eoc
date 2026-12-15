"""Dispatch source text to offline static analyzers."""

from __future__ import annotations

from pathlib import PurePosixPath

from .source_frontend import parse_javascript
from .source_python import parse_manifest, parse_python
from .source_xml import parse_security_csv, parse_xml

PARSER_VERSION = 2


def parse_source(path: str, data: bytes, module: str) -> tuple[list[dict], list[dict]]:
    """Return declaration rows and redacted diagnostics for a source-relative file."""
    name = PurePosixPath(path).name
    extension = PurePosixPath(path).suffix.lower()
    if name in {"__manifest__.py", "__openerp__.py"}:
        return parse_manifest(data, module)
    if extension == ".py":
        return parse_python(path, data)
    if extension == ".xml":
        return parse_xml(data, module)
    if extension == ".csv":
        model = PurePosixPath(path).stem.split("-", 1)[0]
        if model in {"ir.model.access", "ir.access", "ir.rule", "res.groups"}:
            return parse_security_csv(data, module, f"{model}.csv")
    if extension in {".js", ".mjs", ".ts", ".jsx", ".tsx"}:
        return parse_javascript(path, data)
    return [], []
