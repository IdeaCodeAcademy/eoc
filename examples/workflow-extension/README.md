# Fictional workflow extension

The [manifest](workflows.local.yaml) registers a namespaced workflow under
this project. Its Functional Consultant stage prepares a fictional assessment,
then an approval gate waits for an operator. The final deterministic report
references the preceding assessment. The staged procedure is suitable for a
manual or explicit synthetic run.

```sh
python -m eoc workflows validate --project examples/workflow-extension --workflow-config workflows.local.yaml
python -m eoc workflows plan 'review the fictional configuration decision' \
  --workflow sample-configuration-review --project examples/workflow-extension --workflow-config workflows.local.yaml
```

Always place run output and private SQLite data in an authorized project. Use
a temporary copy for examples. See the [authoring guide](../../docs/workflow-authoring.md).
