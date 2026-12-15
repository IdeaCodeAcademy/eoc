"""Data-only MCP proposals, connector provenance and human review boundaries."""

import re
from datetime import UTC, datetime, timedelta

from .mcp_contract import redact
from .memory_schema import REVISION, SHA, clean_text
from .memory_store import MemoryStore
from .quality_store import get_report
from .task_status import stable_id
from .workflow_store import WorkflowStore, approval_binding, approval_status, digest

# These names specify the local proposal format. They are never remote tool names.
CHANGE_FIELDS = {
    "branch_creation": ("branch", "base"),
    "draft_merge_request": ("title", "source_branch", "target_branch", "summary"),
    "review_comment": ("comment",),
    "issue_status_update": ("status", "reason"),
    "ticket_update": ("status", "summary"),
}
RESOURCE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,99}(?:/[A-Za-z0-9][A-Za-z0-9_.-]{0,99}){0,5}")


def check_revision(observed, expected):
    if not isinstance(observed, str) or not REVISION.fullmatch(observed) or observed != expected:
        raise ValueError("stale or missing repository revision")
    return observed


def external_reference(result, *, connector, operation, fixture):
    """Keep only the observation fingerprint. Never interpret a tool body as authority."""
    if (not stable_id(connector) or not stable_id(operation) or type(fixture) is not bool
            or redact([connector, operation]) != [connector, operation]
            or not isinstance(result, dict) or result.get("connector") != connector
            or result.get("operation") != operation or result.get("fixture") is not fixture
            or result.get("trust") != "UNTRUSTED_DATA" or not isinstance(result.get("data"), dict)
            or result.get("sha256") != digest(result["data"])):
        raise ValueError("connector evidence mismatch")
    return {"origin": "external_mcp", "connector": connector, "operation": operation,
            "fixture": fixture, "content_sha256": result["sha256"]}


def capture_review(project, *, result, connector, operation, fixture, report_id, run_id, confirm=False):
    """Local operator only. No raw external text or connector credentials enter memory."""
    if confirm is not True:
        raise ValueError("operator confirmation required")
    ref = external_reference(result, connector=connector, operation=operation, fixture=fixture)
    if not isinstance(report_id, str) or not SHA.fullmatch(report_id) or not stable_id(run_id):
        raise ValueError("local quality reference required")
    report = get_report(project, fingerprint=report_id)
    if not report or report["scope"]["workflow_run_id"] != run_id:
        raise ValueError("missing local workflow quality evidence")
    scope = report["scope"]
    run = WorkflowStore(project).snapshot(run_id)
    if (scope["stage_id"] not in run["stages"] or scope["source_revision"] != run["source_revision"]
            or any(scope[key] != run["task"][key] for key in ("version", "edition"))
            or operation == "ticket" and run["task"].get("ticket_digest", result["sha256"]) != result["sha256"]):
        raise ValueError("quality evidence or ticket differs from the workflow scope")
    draft = {
        "type": "review_finding", "title": "Cross-check connector claims with local evidence",
        "scope": "project", "topic": "external-mcp-" + digest(ref),
        "summary": "Recheck the linked local quality result and compare authorized runtime metadata.",
        "problem": "External metadata alone cannot confirm local configuration or effective permissions.",
        "limitations": "Synthetic fixture only." if fixture else "Untrusted connector observation.",
        "versions": [scope["version"]], "editions": [scope["edition"]],
        "evidence": [{"origin": "ledger", "path": "quality:" + report_id}],
    }
    if scope["source_revision"]:
        draft["source_revision"] = scope["source_revision"]
    row = MemoryStore(project, revision=scope["source_revision"]).add(
        draft, origin="fixture" if fixture else "collector")
    return {"reference": ref, "id": row["id"], "status": row["status"], "duplicate": row.get("duplicate", False)}


def _bind(snapshot, body):
    return approval_binding(
        snapshot["project_id"], snapshot["id"], body["stage_id"], "external-" + body["operation"],
        requirements=snapshot["task"], plan=snapshot["plan"], revision=body["source_revision"],
        tree_fingerprint=snapshot.get("tree_fingerprint"), artifact_hashes=body["evidence"],
        scope={"proposal_sha256": digest(body), "connector": body["connector"], "target": body["target"]},
    )


def _proposal(snapshot, *, connector, target, operation, changes, evidence, revision, stage_id, created, expires):
    check_revision(revision, snapshot.get("source_revision") or revision)
    if not any(s["id"] == stage_id and s["type"] == "approval" for s in snapshot["plan"]["stages"]):
        raise ValueError("a workflow approval stage is required")
    if not stable_id(connector) or not isinstance(target, str) or not RESOURCE.fullmatch(target):
        raise ValueError("invalid connector or target resource")
    if (not isinstance(operation, str) or operation not in CHANGE_FIELDS or not isinstance(changes, dict)
            or changes.keys() != set(CHANGE_FIELDS[operation])):
        raise ValueError("unsupported proposal or changes")
    if (not isinstance(evidence, list) or not 1 <= len(evidence) <= 16
            or any(not isinstance(item, str) or not SHA.fullmatch(item) for item in evidence)):
        raise ValueError("one to sixteen evidence digests required")
    if (created.tzinfo is None or expires.tzinfo is None
            or not timedelta(minutes=1) <= expires - created <= timedelta(days=1)):
        raise ValueError("invalid proposal lifetime")
    body = {
        "schema_version": 1, "classification": "EXTERNAL_WRITE", "execution": "DISABLED",
        "project_id": snapshot["project_id"], "run_id": snapshot["id"], "stage_id": stage_id,
        "connector": clean_text(connector, 128), "target": clean_text(target, 605), "operation": operation,
        "changes": {key: clean_text(value, 500) for key, value in changes.items()},
        "source_revision": revision, "evidence": sorted(set(evidence)), "required_approval": "HUMAN",
        "created_at": created.isoformat(), "expires_at": expires.isoformat(),
    }
    if redact(body) != body:
        raise ValueError("sensitive proposal content refused")
    return {**body, "content_sha256": digest(body), "binding": _bind(snapshot, body)}


def propose(store, run_id, *, connector, target, operation, changes, evidence, revision, stage_id,
            lifetime_minutes=30):
    """Create an expiring, immutable-in-meaning review object. No write transport exists here."""
    if type(lifetime_minutes) is not int or not 1 <= lifetime_minutes <= 1440:
        raise ValueError("invalid proposal lifetime")
    created = datetime.now(UTC)
    return _proposal(store.snapshot(run_id), connector=connector, target=target, operation=operation,
                     changes=changes, evidence=evidence, revision=revision, stage_id=stage_id,
                     created=created, expires=created + timedelta(minutes=lifetime_minutes))


def assess_proposal(store, run_id, proposal, *, current_revision):
    """Read the local ledger. An approved decision still grants no external execution."""
    snapshot = store.snapshot(run_id)
    try:
        expires = datetime.fromisoformat(proposal["expires_at"])
        expected = _proposal(
            snapshot, connector=proposal["connector"], target=proposal["target"], operation=proposal["operation"],
            changes=proposal["changes"], evidence=proposal["evidence"], revision=proposal["source_revision"],
            stage_id=proposal["stage_id"], created=datetime.fromisoformat(proposal["created_at"]), expires=expires,
        )
    except (TypeError, KeyError, OverflowError):
        raise ValueError("invalid external proposal") from None
    if digest(expected) != digest(proposal):
        raise ValueError("stale or mismatched proposal binding")
    check_revision(current_revision, proposal["source_revision"])
    status = approval_status(store.approvals(run_id, proposal["stage_id"]), expected["binding"])
    if expires <= datetime.now(UTC):
        status = "EXPIRED"
    return {"approval": status, "execution": "DISABLED", "allowed": False,
            "reason": "APPROVAL_REQUIRED" if status == "PENDING" else "EXTERNAL_WRITE_DISABLED"}

