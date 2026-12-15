# Custom workflow template

Copy the [fictional workflow definition](../examples/workflow-extension/workflows/sample-configuration-review.yaml)
into an authorized project and adapt its ID, output fields and stages. Add
its project-relative path to a manifest with `schema_version: 1`, a unique
`namespace` and a `workflows` list. Validate with `python -m eoc workflows
validate --project "$PROJECT" --workflow-config workflows.local.yaml`.

For a configuration review, define these responsibilities:

1. A Phase 5 Functional Consultant records the relevant configuration
   setting, acceptance criteria and unresolved evidence.
2. An operator gate binds that article to the scope of reviewing the design.
3. The local report operation generates a report from admitted evidence.

Use `required_outputs` for the actual keys each admitted stage provides.
Dependent stages reference stage IDs in `depends_on`. Set `max_attempts`,
`retryable_errors` and `backoff_seconds` for a bounded recovery path.
Never embed commands or external approval credentials in a workflow file.
