"""Bind a synthetic Phase 11B assessment to the Phase 11C transfer checks."""

from pathlib import Path
from tempfile import TemporaryDirectory

from .migration_diff import compare
from .migration_plan import assess
from .migration_snapshot import capture, validate
from .platform_support import redirected
from .runner_contract import inventory
from .runtime_fixture import MODEL, MODULE, SERIES, build

# Model member -> exported value / transfer check, reconciliation policy.
_FIELDS = {
    "reference": ("reference", "Strip only this import's namespace before comparison."),
    "name": ("name", "Compare the full display value."),
    "company_id": ("company", "Resolve the synthetic company by name and check the target relation."),
    "category_id": ("category", "Match the unique synthetic category by name and verify its target ID."),
    "responsible_id": ("responsible", "Match the operator login and verify the target user ID."),
    "purchase_amount": ("amount", "Compare amounts and group totals by company and currency."),
    "currency_id": ("currency", "Resolve by currency code and verify the target currency ID."),
    "state": ("state", "Replay allowed lifecycle transitions and verify the terminal selection."),
    "active": ("active", "Restore the archive flag and include inactive records in counts."),
}
REQUIRED_CHECKS = tuple(sorted(
    {check for check, _ in _FIELDS.values()} |
    {"counts", "required", "archived", "totals", "unique_ids", "relations", "complete_mapping", "target_default"}
))


def mapping_plan(root: Path, version: str, target: str = "20.0") -> dict:
    """Compare fresh copies of both fixtures in an owned, disposable subdirectory."""
    if version not in SERIES or target not in SERIES or SERIES.index(version) <= SERIES.index(target):
        raise ValueError("Choose two supported Community series in ascending order.")
    if redirected(root) or not root.is_dir():
        raise ValueError("Provide an existing local scratch directory.")
    options = {"modules": [MODULE], "features": [
        {"name": "Asset register", "module": MODULE, "model": MODEL, "stored": True},
    ]}
    config = {"name": "matrix-transfer", "synthetic": True, "options": options}
    result = {"source": version, "target": target, "model": MODEL, "runtime_verification": "NOT RUN"}
    with TemporaryDirectory(prefix="eoc-11c-mapping-", dir=root) as directory:
        project = Path(directory).resolve()
        for side, series, revision in (("source", version, 1), ("target", target, 2)):
            folder = f"{side}/custom-addons"
            addon = build(project / folder, series, revision)
            result[f"{side}_sha256"] = inventory(addon)["sha256"]
            config[side] = {"version": series, "edition": "community", "custom_addons": [folder]}
        validate(project, config)
        before, after = [capture(project, config, side) for side in ("source", "target")]
        differences = compare(before, after)
        assessment = assess(before, after, differences, options)
    fields = [d for d in differences if d["kind"] == "field" and d["model"] == MODEL]
    unchanged = {row["name"] for row in fields if row["status"] == "UNCHANGED"}
    added = [row["name"] for row in fields if not row["before"] and row["after"]]
    if unchanged != _FIELDS.keys() or added != ["review_note"] or len(fields) != len(_FIELDS) + 1:
        raise ValueError("Transfer fields differ from the inspected declarations. Review the mapping.")
    result["static_changes"] = [
        {key: row[key] for key in ("kind", "name", "status")} for row in differences
        if row["status"] != "UNCHANGED"
    ]
    result["proposals"] = [
        {key: row[key] for key in ("name", "status", "transformation", "reconciliation", "missing_evidence")}
        for row in assessment["mappings"]
    ]
    result["fields"] = {
        name: {"target": name, "check": check, "policy": policy} for name, (check, policy) in _FIELDS.items()
    }
    result["target_only"] = {"review_note": "Optional target field. Leave unset on import."}
    result["identity"] = "Allocate target IDs and report source-to-target pairs. Re-resolve foreign keys."
    result["required_checks"] = list(REQUIRED_CHECKS)
    return result
