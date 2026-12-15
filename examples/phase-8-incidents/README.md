# Incident candidate inputs

These six records condense earlier EOC investigations into reviewable input. Each records the observed problem, root cause or uncertainty, resolution, applicability, limitations and original evidence paths. The JSON files contain no human identity, approval, lifecycle state or generated authority. The local store assigns those fields.

| Candidate | What a reviewer can check | Example task |
| --- | --- | --- |
| [Legacy access](01-access.json) | The proposed filename, omitted authoring guidance and later design check | Design a company-scoped addon |
| [Context overflow](02-context.json) | The design and review minima and a rendering boundary | Review a stage over its context limit |
| [Coordinator timeout](03-timeout.json) | Direct child completion, original manual admission and later recovery tests | Reconcile a timed-out research call |
| [Sandbox](04-sandbox.json) | Blocked Docker access and separate operator execution | Plan QA without daemon access |
| [Local runner](05-runner.json) | Operation binding, observed test counts and independent review | Validate a runner result |
| [Concurrent activation](06-concurrency.json) | The original unavailable API and competing transaction outcomes | Test a lifecycle race |

All six describe EOC observations in the same Odoo 20.0 Community source scope. Knowledge references identify material relevant to the workload or test design. Historical host behavior comes from the incident evidence itself. Recheck the host and applicable source before reusing any recommendation.

The [demonstration](../../docs/phase-8-demonstration.md) loads the original drafts and verifies their exclusion from recall. Only separate copies in a fresh temporary project undergo simulated review, approval and activation. The [offline tests](../../tests/test_phase_8_incidents.py) exercise the six searches and static access controls without a checkout, hosted agent or database server.

From the repository root, try one draft in a disposable project. Read the returned `CANDIDATE` status and inspect the evidence before considering any further action.

```sh
project="$(mktemp -d)"
python3 -B -m eoc memory add --project "$project" --input examples/phase-8-incidents/01-access.json --format json
```
