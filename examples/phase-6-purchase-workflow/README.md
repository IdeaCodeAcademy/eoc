# Supervised Company A purchase approval investigation

This example reproduces the run summarized in the [Community demonstration](../../docs/phase-6-community.md). The [task](task.json) contains the four acceptance criteria and indexed evidence pointers. The [manual result content](manual-results.json) records the analyst and architect artifacts supplied from the Phase 5 investigation. [Observed results](observed.json) contains the actual CLI outcomes, static evidence digests, context sizes and gate state. Local run identities and caches stay in the authorized project.

## Run against the pinned index

Use `PROJECT` for the authorized local project with an existing `eoc.local.yaml` source configuration and current Community 20.0 index at revision `3cd2912ec1fd23193316157c1fa0001226b5cda0`. From the EOC repository root, run the commands below. Exit 10 at run and resume means there is pending input or approval.

```sh
python -m eoc source status --project "$PROJECT" --config eoc.local.yaml
python -m eoc workflows run feature-development --project "$PROJECT" \
  --source-config eoc.local.yaml --mode supervised \
  --input examples/phase-6-purchase-workflow/task.json \
  --available source_read --authorize source_read \
  --available test_generation --authorize test_generation --explain
```

Set `RUN_ID` to the identifier printed by `workflows run`. For the analyst stage set `STAGE=analyze` and run the block below. After the first resume needs an architect result, repeat it with `STAGE=design`. The exported identity binds the supplied content to this project, run, stage and input.

```sh
WORK=$(mktemp -d)
python -m eoc workflows export-stage "$RUN_ID" --project "$PROJECT" \
  --stage "$STAGE" > "$WORK/package.json"
python - "$STAGE" "$WORK/package.json" "$WORK/result.json" <<'PY'
import json
from pathlib import Path
import sys

stage, package_path, result_path = sys.argv[1:]
package = json.loads(Path(package_path).read_text())
content = json.loads(Path("examples/phase-6-purchase-workflow/manual-results.json").read_text())
Path(result_path).write_text(json.dumps({**content[stage], **package["identity"]}, indent=2))
PY
python -m eoc workflows import-stage "$RUN_ID" --project "$PROJECT" \
  --stage "$STAGE" --input "$WORK/result.json"
python -m eoc workflows resume "$RUN_ID" --project "$PROJECT"
```

Read the gate without deciding it. Final status should be `WAITING_APPROVAL`.

```sh
python -m eoc workflows status "$RUN_ID" --project "$PROJECT"
python -m eoc workflows history "$RUN_ID" --project "$PROJECT" --stage design-approval
python -m eoc workflows export "$RUN_ID" --project "$PROJECT" --format json
```

The deterministic stages read indexed declarations only. The second resume generates the human approval checkpoint. QA and release preparation are described in the Community demonstration and remain pending as workflow stages. Use the isolated synthetic evaluation for approval, rejection, stale approvals, retry and recovery.
