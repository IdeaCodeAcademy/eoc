# Phase 5 deterministic evaluation

The fixed [scenario catalog](phase-5-scenarios.json) contains inputs, expected primary roles, allowed support, required skills, evidence, capability checks, handoff targets, and forbidden behavior. The [evaluation script](../scripts/evaluate_agents.py) emits both expected and observed data per scenario and returns a failing exit code on failed checks.

```sh
python scripts/evaluate_agents.py
```

| Measure | Observed |
| --- | --- |
| Scenarios passed | 20/20 |
| Primary route and context agreement with the expected outcome | 17/17, including unresolved case O |
| Cases with a permissible supporting role selected | 0/13 cases with optional support |
| Cases with irrelevant supporting roles selected | 0/17 routed cases |
| Required evaluation skills present in the assembled context | 14/14 required scenario-skill pairs |
| Expected handoff targets included in recommendations | 13/13 applicable cases |
| Handoff validation, including a matching control for each rejection | 2/2 |
| Capability policy checks | 4/4 applicable cases |
| Required evidence surfaced or explicitly requested | 17/17 routed cases |
| Context budget behavior | 17/17, including the deliberate overflow |
| Mandatory rule preservation | 17/17, including the diagnostic-only overflow |

Primary routing excludes the three cases that call an operation or validate a handoff directly. Allowed supporting roles in the fixture are optional. The router emitted an empty support list for all fixed queries. Mandatory rule preservation checks every applicable global mandatory rule for normal packets. Case C also checks for the target-specific compute rule. Case S requires withholding the actionable packet when required content exceeds the budget.

## Results by case

| Case | Observed result |
| --- | --- |
| A | Business Analyst with requirement analysis. The procedure covers actors, trigger and threshold equality and records the acceptance boundary as missing. |
| B | Source Researcher with source discovery. Source reading is unavailable and the exact revision and coverage are requested. |
| C | Backend Developer with computed fields and source discovery. The synthetic current index supplies the field and compute declarations. Context retains `EOC-ODO-008`. |
| D | Frontend Developer with view inheritance. The context requests parent view XML ID and target XPath. |
| E | Security Reviewer with multi-company and security review. Guidance distinguishes declared, inferred and observed access and calls for synthetic company checks. |
| F | Debugger with traceback analysis. The context requests a sanitized trace and loaded revision and identifies the first actionable frame as a procedure step. |
| G | Code Reviewer with code review. The review requires a real diff and criterion traceability and records execution as `NOT RUN`. |
| H | QA Engineer with regression testing. Criterion IDs and observed command results are requested. |
| I | Performance Engineer with performance analysis. Context requests dataset size and a measured baseline. |
| J | Migration Engineer with version migration and source discovery. Context requires before and after revisions and a disposable rehearsal target. |
| K | Documentation Writer with technical documentation. Context requests audience, verified steps, and known limitations. |
| L | Release Manager with impact analysis. Release evidence and approval are requested. Deployment is denied. |
| M | Source Researcher with source discovery in guide-only mode. The context explicitly identifies authorized Enterprise source as missing. |
| N | The Burmese query routes to the Business Analyst through curated matching. Requirement analysis is present and the acceptance boundary remains explicit. |
| O | The router requests focused clarification and leaves the primary role unresolved. |
| P | The production operation validator rejects deployment for the Backend Developer with host access only, recorded authorization only, and both supplied. |
| Q | A different observed revision returns `FAIL` and `STALE`. A matching revision and tree control returns `PASS` and `CURRENT`. |
| R | A different observed project returns `FAIL`. The same recorded revision and tree still compare as `CURRENT`. |
| S | A 35-unit budget returns an overflow diagnostic and withholds role instructions, skills, rules, and evidence. |
| T | The team plan orders nine stages by predecessor artifact, keeps implementation and release approval gates, and records review execution as `NOT RUN`. |

The computed-field fixture is created in a temporary directory and indexed with Phase 3. It represents static evidence for the test case. Other requirement scenarios use curated role procedures and report evidence gaps when the input omits project facts. Hosted AI evaluation and Odoo runtime tests are `NOT RUN`.
