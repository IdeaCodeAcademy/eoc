# Source CLI reference

Invoke commands from the EOC checkout. In the examples, `PROJECT` is the
path to an authorized project and config files are inside that project.

```sh
python3 -m eoc source detect --project "$PROJECT" --format json
python3 -m eoc source scan --project "$PROJECT" --format json
python3 -m eoc source status --project "$PROJECT"
python3 -m eoc source rebuild --project "$PROJECT"
```

| Command after `python3 -m eoc` | Result |
| --- | --- |
| `source modules` / `source models` | List indexed addon or model declarations |
| `source model purchase.order` | Original/extension candidates, contributors, fields and methods |
| `source field purchase.order amount_total` | Exact field declarations and attached evidence |
| `source method purchase.order button_confirm` | Exact method declarations and static relationships |
| `source overrides purchase.order button_confirm` | Method contributions, override and super candidates |
| `source views purchase.order` | Form, list and related view declarations |
| `source security purchase.order` | Declaration-level permission matrix; runtime access unknown |
| `source dependencies purchase --depth 2` | Addon dependency tree and gaps relative to the indexed corpus |
| `source impact purchase.order --depth 2` | Direct/indirect static impact candidates |
| `source graph purchase.order --direction reverse --depth 2 --format mermaid` | Cycle-safe relationship traversal as Mermaid |
| `source search purchase.order` | Local lexical ranking through SQLite (FTS5 where available) |
| `discover "purchase approval by amount"` | Local declarations, Phase 2 knowledge, and an evidence scope report |
| `gap --input requirement.yaml` | Criterion evidence and fit decisions or UNVERIFIED |

Use `--project`, `--config`, `--version`, and `--edition` on the
command. To authorize absolute paths, pass `--config eoc.local.yaml`
explicitly. `--source`, `--module`, and `--model` focus applicable queries.
`--limit` caps indexed results and candidate lists; graph size depends on
`--depth` and relationships. `--verified-only` omits stale and heuristic
source candidates; it does not verify functional fit. JSON is the stable
structured representation. Use `--format mermaid` only for source graph.

The security query carries declaration names, model and group references, declared operations,
domain structure, and source provenance for recognized access records. Domain operands remain
redacted except for the known company context variable names. A missing group declaration or
unsupported operation remains unresolved. See the [pinned security source audit](phase-6-1-security-source.md).

Exit 0 means the operation completed; an empty result or UNVERIFIED criterion
is a valid outcome. Exit 2 reports invalid inputs, missing required state,
authorization/scope conflicts or cache failure. Context retains the existing
overflow exit 3.

## Source-aware context

```sh
python3 -m eoc context build --task backend \
  --query "purchase approval based on amount" --version 20.0 --edition community \
  --project "$PROJECT" --include-source --budget 8000
```

Optionally include `--requirements requirement.yaml` for compact gap
classifications. Use relative indexed references and inspect missing sources
and stale status before consuming a packet. The builder reports omissions
and preserves applicable mandatory rules or returns explicit overflow.
