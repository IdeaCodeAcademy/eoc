"""Exercise the Phase 9 acceptance matrix on disposable ledgers and local SDK peers."""

import json
import os
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]

from eoc.mcp_contract import SDK, MCPFault
from eoc.mcp_server import require_sdk
from scripts.evaluate_phase_7 import _cases, _execute

PROTOCOL = "integration.test_phase_9_protocol.ProtocolTests"
CLIENT = "integration.test_phase_9_client.ConnectorProtocolTests"
TICKET = "integration.test_phase_9_ticket.TicketWorkflowTests"
SERVICE = "test_phase_9_services.ServiceTests"
DRAFT = "test_phase_9_proposals.ProposalTests"
POLICY = "test_phase_9_mcp.PolicyTests"

# The last field describes only the assertions in the named test. Emit it after success.
SCENARIOS = {
    "A": (PROTOCOL, "test_a_stdio", "Initialize STDIO and read project status.",
          "The local SDK probe read project status over STDIO."),
    "B": (PROTOCOL, "test_b_http", "Initialize authenticated Streamable HTTP on loopback.",
          "The local HTTP client negotiated the target protocol and searched knowledge."),
    "C": (PROTOCOL, "test_c_negotiation", "Negotiate supported versions and handle an unknown version.",
          "Supported versions matched. The unknown version selected the SDK target."),
    "D": (PROTOCOL, "test_d_pagination", "Discover the complete paginated tool registry.",
          "The tool names matched the registry, schemas validated and an invalid cursor was rejected."),
    "E": (PROTOCOL, "test_e_invocation", "Invoke a bounded knowledge search.",
          "One result matched the advertised output contract over HTTP."),
    "F": (PROTOCOL, "test_f_resource", "Discover and read a scoped rule resource.",
          "The client discovered a rule template and read EOC-SEC-001."),
    "G": (PROTOCOL, "test_g_prompt", "Retrieve the module design prompt under the current grants.",
          "The Myanmar query survived. Unauthorized memory and extra grant arguments were excluded."),
    "H": (PROTOCOL, "test_h_invalid", "Deny invalid tool arguments without reflecting private input.",
          "Project and profile overrides and a boolean page limit returned VALIDATION_FAILED."),
    "I": (PROTOCOL, "test_i_unknown", "Distinguish unavailable tools from denied reads.",
          "Unknown deployment returned UNSUPPORTED_CAPABILITY and restricted test access returned PERMISSION_DENIED."),
    "J": (CLIENT, "test_j_unavailable", "Bound retries against an unavailable connector.",
          "One retry produced two attempts. The missing executable returned CONNECTOR_UNAVAILABLE."),
    "K": (CLIENT, "test_k_timeout", "Stop waiting for a slow fixture peer.",
          "The delayed connector returned TIMEOUT."),
    "L": (CLIENT, "test_l_interrupted", "Recover after a peer disconnects.",
          "The interrupted read returned CONNECTOR_UNAVAILABLE. A fresh inspection returned AVAILABLE."),
    "M": (CLIENT, "test_m_oversized", "Reject an oversized connector response.",
          "The fixture read returned RESULT_TOO_LARGE."),
    "N": (PROTOCOL, "test_n_scope", "Reject unauthorized project resources.",
          "Cross-project, restricted memory, file and traversal resource requests failed."),
    "O": (SERVICE, "test_cross_project_memory", "Isolate memory between projects.",
          "Foreign memory was unavailable through show, search and context generation."),
    "P": (CLIENT, "test_p_stale_revision", "Reject a GitHub response at the wrong revision.",
          "The mismatched fixture file returned STALE_EVIDENCE."),
    "Q": (SERVICE, "test_stale_workflow", "Invalidate a workflow after its evidence changes.",
          "Both status and report returned STALE_EVIDENCE after the project file changed."),
    "R": (DRAFT, "test_external_write", "Disable all proposed external writes.",
          "Five proposal forms stayed disabled, merge was rejected and the approval ledger remained empty."),
    "S": (DRAFT, "test_missing_approval", "Require an independent human decision.",
          "The draft remained pending. An injected approval and an edited body were rejected."),
    "T": (POLICY, "test_t_redaction", "Protect sensitive tool data and diagnostic receipts.",
          "The synthetic credential, private path and email were absent from output and audit records."),
    "U": (CLIENT, "test_u_ticket", "Retrieve the authorized fictional Odoo ticket.",
          "The fixture returned EOC-MCP-DEMO-001, the 5,000,000 MMK amount and a matching digest."),
    "V": (CLIENT, "test_v_github", "Retrieve synthetic GitHub source at the configured pin.",
          "The purchase manifest fixture matched the repository, revision and requested path."),
    "W": (CLIENT, "test_w_gitlab", "Review a synthetic GitLab merge request.",
          "The mapped GitLab fixture read returned open merge request 8."),
    "X": (SERVICE, "test_memory_context", "Include only current, authorized memory in context.",
          "The active lesson accompanied mandatory rules and source. A stale pin blocked retrieval."),
    "Y": (SERVICE, "test_myanmar_discovery", "Discover purchase approval from a Myanmar query.",
          "The local index returned purchase.order and knowledge included EOC-KB-PUR-002."),
    "Z": (TICKET, "test_ticket_workflow", "Process the fictional ticket through local EOC ledgers.",
          "The workflow awaited design approval, the memory remained a candidate and both proposals stayed disabled."),
}
SUPPLEMENTAL = {
    "credentials": (CLIENT, "test_per_process_secret_isolation", "Isolate connector credentials.",
                    "Two peers used separate synthetic values and returned redacted names."),
    "untrusted_content": (DRAFT, "test_untrusted_business_content", "Prevent authority changes from external text.",
                          "The injected ticket failed mapping. A sanitized candidate carried no approval."),
    "duplicate": (PROTOCOL, "test_e_invocation", "Repeat the same read without side effects.",
                  "Duplicate structured results matched and no project state directory appeared."),
    "output_schema": (POLICY, "test_output_contract", "Reject invalid and oversized tool outputs.",
                      "Malformed output failed validation and the size limit blocked a large payload."),
    "cancellation": (PROTOCOL, "test_cancellation", "Honor an MCP cancellation and keep serving.",
                     "The client received cancellation for its request and a subsequent ping succeeded."),
    "fixture_boundary": (DRAFT, "test_live_fixture_separation", "Separate fixture and real connector references.",
                         "A live label and a different connector name both failed the fixture reference check."),
}


def evaluate():
    try:
        require_sdk()
    except MCPFault:
        sdk_ready = False
    else:
        sdk_ready = True
    outcomes = {}

    def run(spec):
        group, method, expected, verified = spec
        identifier = f"{group}.{method}"
        if identifier not in outcomes:
            if group.startswith("integration.") and not sdk_ready:
                outcomes[identifier] = {"status": "NOT RUN", "outcome": "Pinned SDK unavailable."}
            else:
                suite = unittest.TestLoader().loadTestsFromName(identifier)
                outcomes[identifier] = _execute(identifier, {case.id(): case for case in _cases(suite)})
        row = outcomes[identifier]
        return {"test": identifier, "expected": expected, "status": row["status"],
                "observed": verified if row["status"] == "PASS" else row["outcome"]}

    # The SDK retains the original stderr descriptor for STDIO subprocesses.
    with open(os.devnull, "w", encoding="utf-8") as sink, redirect_stdout(sink):
        scenarios = {name: run(spec) for name, spec in SCENARIOS.items()}
        supplemental = {name: run(spec) for name, spec in SUPPLEMENTAL.items()}

    def ratio(rows):
        return [sum(row["status"] == "PASS" for row in rows.values()), len(rows)]

    statuses = {row["status"] for row in outcomes.values()}
    status = "FAIL" if "FAIL" in statuses else "BLOCKED" if "NOT RUN" in statuses else "PASS"
    return {
        "schema_version": 1, "status": status, "required_sdk": SDK,
        "scope": "Disposable projects, local SDK transports and fixture peers only.",
        "scenarios": scenarios, "supplemental": supplemental,
        "metrics": {"scenarios_passed": ratio(scenarios), "supplemental": ratio(supplemental)},
        "limits": [
            "Ratios count required scenarios. E and the duplicate read check share one HTTP test.",
            "Provider responses and runtime metadata are synthetic. No live connector or hosted AI was tested.",
            "Cancellation checks the protocol response and session recovery only.",
        ],
    }


if __name__ == "__main__":
    report = evaluate()
    print(json.dumps(report, ensure_ascii=False, indent=2))
    raise SystemExit(0 if report["status"] == "PASS" else 1)
