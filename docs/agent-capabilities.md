# Agent capability model

A role declares `knowledge_read`, `source_read`, `source_discovery`,
`code_proposal`, `workspace_edit`, `test_generation`, `test_execution`,
`database_read`, `database_write`, `git_read`, `git_write`,
`external_communication` and `deployment`. Missing declarations default to
`DENIED`. `allowed_operations` narrows the declaration and
`restricted_operations` takes priority.

| State | Interpretation |
| --- | --- |
| `ALLOWED` | The role, available mechanisms, scope, policy and recorded user authorization permit the proposed operation. |
| `CONDITIONAL` | Authorization or a required disposable scope still needs to be established. |
| `DENIED` | Role, policy, production scope or a Phase 5 operation boundary precludes the request. |
| `UNAVAILABLE` | No tool was established in this host, or the role or policy explicitly records the capability as unavailable. |

EOC keeps declared, available, authorized and effective values separately.
An explicit role or incoming handoff grants no permissions. For the local
capability diagnostic, `--available` records an observed host tool and
`--authorize` records the operator's actual user authorization. These inputs
do not add a tool to the host. Only current authorized local indexed evidence
supplies EOC's `source_read` and `source_discovery` signal in context.

```sh
python -m eoc agents capabilities odoo-backend-developer \
  --scope disposable --available test_execution --authorize test_execution --operation test_execution
python -m eoc agents capabilities odoo-backend-developer \
  --scope production --available deployment --authorize deployment --operation deployment
```

The first validates a proposal under the stated facts. The second returns
`REJECTED` and exit 4. EOC refuses deployment and external communication in
Phase 5. Database operations and test execution require a disposable scope
when the role supports them. The capability checker performs no operation.
Where EOC owns a decision, it runs the strict role, data and capability checks.
Permissions on shell, network, model and user data remain host controls.

Use `--project` and `--capability-policy` to apply an explicit JSON-compatible
YAML file containing `schema_version: 1` and optional `organization` and
`project` maps. Policy layers narrow the final result and cannot widen the
role or host. A project entry of `ALLOWED` cannot waive an organization denial.
See the [fictional policy](../examples/skill-extension/capabilities.local.yaml).
