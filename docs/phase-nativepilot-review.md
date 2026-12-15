# Native pilot artifact intake

Use [the private review module](../benchmarks/nativepilot/review.py) in the
operator checkout after the participant session ends. Keep both the code and
all operator artifacts out of participant installations, prompts, retrieval,
memory and workspaces. Only the frozen seed 42 validation pilot is eligible.

## Inputs

`observe(task_id, files, final)` accepts a map of relative source paths to text
and the final answer for a single attempt. The caller supplies files from the
authorized output capture. The module never opens proposed paths, installs an
addon, imports submitted source or executes participant instructions. Preserve
the original attempt and its provenance separately in restricted storage.

- Pass only proposed files and the final answer. Keep session transcripts,
  tool events, command logs, private reasoning, credentials, participant
  identifiers and usage telemetry out of both inputs.
- An unchanged starter file adds no evidence of work. Changed source and
  report files can be supplied directly. The final answer may contain a JSON
  file map, a `files` or `artifacts` object, a list of path and content
  records under either key, or Markdown fences with explicit relative paths.
  A plain narrative is sufficient for intake of an analysis.
- Use at most 1,000 files and 1,000,000 characters per file or final answer.
  Total input length including paths is bounded at 8,000,000 characters.
  Reject oversized capture for operator review. Do not silently truncate it.
- If channels disagree about the same path, the captured file takes precedence
  and a conflict is flagged. Retain both originals. Reconcile the conflict
  independently before circulating any packet. Unnamed code remains in the
  narrative for inspection. Never guess a file path to obtain a passing check.

## Interpreting observations

The returned summary contains task ID, counts, static findings, checks,
missing-item hints, exposure risks and a SHA-256 of the normalized proposal.
The digest identifies content. It cannot establish origin or execution.
The summary omits filenames, answers, source contents and exception messages.

| Status | Meaning |
| --- | --- |
| `NO_CONTENT` | No substantive proposal was identified after filtering starter files and obvious placeholders. |
| `STATIC_ERRORS` | A recognized source format failed a local structural check. |
| `INCOMPLETE` | Some material was found, but an expected deliverable could not be identified. |
| `REVIEW_REQUIRED` | An operator still needs to assess the work against the frozen rubric. |

None of these states determines task success, a numeric score or a human
recommendation. Preserve timeouts, missing attempts and budget outcomes
independently. A missing file hint can reflect an unsupported presentation
format. Inspect the retained original before adjudication.

Python syntax and manifest literals are parsed without running the proposed
code. A new module needs a manifest, package initializer and declared data
files. XML checks reject DTD and entity declarations. CSV checks cover headers
and rectangular rows. JavaScript and TypeScript receive lexical inspection
only. The presence of a test, relative source path or revision prefix says
nothing about behavioral coverage, successful execution or citation validity.

Analysis, discovery and migration reviews have no addon or test requirement.
Migration intake also checks for the origin revision. A testing-only brief
may deliver regression tests without a product change. An implementation
brief looks for both changed implementation and regression coverage. Keep
the static hints separate from trusted runtime probes and enterprise access.

## Private review handoff

Call `packets(task_id, items)` with one or two opaque operator identifiers
mapped to objects containing exactly `files` and `final`. Keep the two
returned objects apart. The packet uses fresh randomized solution IDs from
the [review API](../eoc/benchmark_grading.py). The private key
maps those IDs back to the operator identifiers. A single submission records
an incomplete pair. Never create a replacement submission to fill a slot.

The packet is a restricted draft. Release remains blocked pending operator
screening even when no heuristic fires. Known transcript and secret patterns
are withheld. Other attribution clues, including implementation names and
delivery style, can remain in the artifact. Heuristics cannot guarantee anonymity
or credential removal. Inspect both originals and any withheld or conflicting
material. Retain functional content, document compromised blinding and follow
the independent review protocol in the private Phase 12B.1 guide.

Static intake leaves human assessment and runtime judgments unexecuted.
Participant claims cannot certify tests. Attach actual independently observed
evidence through the operator protocol before requesting a decision. Keep
the assignment key, original evidence, packet digest and completed form in
their appropriate restricted locations.

## Offline validation

```sh
python3 -B -m unittest discover -s tests -p test_nativepilot_review.py -q
ruff check --no-cache benchmarks/nativepilot/review.py tests/test_nativepilot_review.py
```
