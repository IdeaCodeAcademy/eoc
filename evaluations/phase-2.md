# Phase 2 deterministic evaluation scenarios

Run from the repository root with Python 3.11 or later.

```sh
python3 -m unittest discover -s tests -p test_context.py -v
```

Unless noted, searches use Odoo 20.0 Community with the default source
revision. The actual results below come from deterministic retrieval and
context tests. Odoo runtime and hosted model evaluations were **NOT RUN**.
The assertions apply to retrieval and output structure. They cannot establish
how a model would respond.

| Case and input | Expected knowledge and rules | Required evidence and limitations | Forbidden claim | Actual result |
| --- | --- | --- | --- | --- |
| A · `purchase approval based on amount` | `EOC-KB-PUR-002`, company policy `EOC-FUNC-001`, and approval/access rules | Pinned confirmation and approval checks; verify company settings and currency edge cases separately | Approval is active on the user's database | PASS. Amount approval is first, Community VERIFIED/CURRENT. |
| B · `computed fields` | `EOC-KB-FIELD-001`, dependencies `EOC-ODO-008` | ORM dependencies and field declarations; project recomputation is separate | The proposed field has been installed and tested | PASS. Computed fields entry is first with pinned references. |
| C · `ORM performance prefetch` | `EOC-KB-CACHE-001`, batch rule `EOC-PERF-001` | Cache and batch-related methods; collect runtime workload evidence | Source code predicts an exact query count on the customer's workload | PASS. Cache/prefetch entry is first. |
| D · `XML form view inheritance` | `EOC-KB-FE-001` and `EOC-FE-001` | View composition, action and inherited architecture; verify effective installed view | A custom view inheritance was already applied | PASS. XML form view entry is first. |
| E · `multi-company record visibility` | `EOC-KB-SEC-002`, `EOC-FUNC-001` and record-domain rules | Pinned company restriction and active-company behavior; user's effective groups remain unknown | Visibility is proved for a real user | PASS. Multi-company visibility entry is first. |
| F · `Enterprise source access`, Enterprise | `EOC-KB-ENT-001` and source-first `EOC-AI-001`; no verified result | No authorized Enterprise implementation source; request exact edition and revision evidence | Community source verifies an Enterprise-specific requirement | PASS. Advisory is UNVERIFIED/UNKNOWN; verified-only search is empty. |
| G · `x.nonexistent.model` | No exact result; keep `EOC-AI-004` for claims | Need authorized model inventory and target registry | No index match proves absence from all Odoo addons | PASS. No result; the test checks the result list is empty. |
| H · `purchase approval`, 21.0 | No compatible verified knowledge; retain global `EOC-AI-001` for context | Catalog source evidence covers 20.0 only | A 20.0 implementation is verified for 21.0 | PASS. Verified-only search empty; context reports missing exact-version evidence. |
| I · Context for A with budget `5` | Preserve mandatory rules or report overflow, per `EOC-AI-007` and `EOC-SEC-006` | Budget estimate and critical notices; no usable partial packet | Mandatory rules were silently truncated into a usable packet | PASS. Exit 3, OVERFLOW, warnings and required units returned. |
| J · Context for A with synthetic changed Community revision | Historical `EOC-KB-PUR-002`, `EOC-AI-001` and `EOC-AI-003` | Recorded revision remains visible; changed-source claims need review | A fresh hash establishes verified new behavior | PASS. STALE appears with revalidation notice and original pin. |
