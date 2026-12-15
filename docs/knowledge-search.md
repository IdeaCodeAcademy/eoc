# Offline knowledge search

From a repository checkout, Python 3.11 or newer can validate and search the canonical knowledge registry. Searches use local files and the Python standard library. EOC does not contact an AI provider, Odoo runtime, or external database.

## CLI

Run the following commands from the checkout root. To use another authorized checkout, put `--root /path/to/checkout` before the `knowledge` command group.

| Command | Result |
| --- | --- |
| `python -m eoc knowledge validate` | Validates metadata, evidence, references and coverage. |
| `python -m eoc knowledge list --version 20.0 --edition community` | Lists applicable records and their evidence and freshness statuses. |
| `python -m eoc knowledge search "purchase approval" --version 20.0 --edition community` | Ranks records matching the business topic. |
| `python -m eoc knowledge search purchase.order --module purchase --model purchase.order` | Matches the Odoo identifier and limits the scope to its module and model. |
| `python -m eoc knowledge show EOC-KB-ORM-001` | Returns the selected document with its provenance metadata. |
| `python -m eoc knowledge related EOC-KB-ORM-001` | Lists direct incoming and outgoing relationships. |
| `python -m eoc knowledge coverage` | Shows the declared coverage, including partial, blocked and planned topics. |
| `python -m eoc knowledge stale` | Lists records with a changed source revision based on the current observations. |
| `python -m eoc knowledge export --format json` | Exports canonical records, metadata and Markdown bodies. |
| `python -m eoc knowledge build --format json` | Creates or synchronizes the local derived index and reports its size and update counts. |
| `python -m eoc knowledge build --rebuild` | Reprocesses every registered document. |

Use `--format json` for structured output from any action. Search output includes IDs, paths, scoped verification status, freshness, scores, and selection reasons. `--limit` defaults to 10 for search and has no default cap for list, stale, or export. `--verification` and `--verified-only` filter evidence status, while `--freshness` on search, list, and export filters whether evidence is current, stale or unknown. `--version`, `--edition`, `--category`, `--module`, and `--model` filter applicable metadata on search, list, stale, and export. Show accepts version and edition scope for evidence reporting.

An empty result is a successful search with zero matches. It does not establish that a feature is absent from Odoo. CLI exit 1 reports an invalid catalog and exit 2 reports invalid arguments, missing IDs, unsafe index paths, or other command errors. Run `python -m eoc knowledge search --help` for the exact options.

The following lines show the first result from `python -m eoc knowledge search "purchase approval" --version 20.0 --edition community --limit 1` in the Phase 2 catalog.

```text
EOC-KB-PUR-002 | Purchase approval based on amount | VERIFIED | CURRENT | knowledge/functional/purchase/amount-approval.md
  708 | exact alias; title terms: approval, purchase; alias terms: approval, purchase; keyword terms: approval, purchase; technical terms: purchase; topic terms: purchase; body terms: approval, purchase; exact target series: 20.0; evidence: VERIFIED
```

## Ranking and matching

The index uses Unicode-normalized case-insensitive tokens from the registered document bodies, topic and category, technical identifiers, titles, keywords, and aliases. Lexical ranking prioritizes exact knowledge IDs, titles, curated aliases, technical identifiers and keywords. Term coverage, the exact target series and scoped evidence quality influence the order. Stale records receive a penalty and show their revalidation status. When scores tie, the knowledge ID gives a stable order. A lookup shaped like a dotted Odoo identifier requires a corresponding exact match rather than a partial word alone.

The implementation supports English technical identifiers and curated Myanmar aliases when they are declared in the catalog. It has no language model, embeddings, translation, stemming, or general multilingual semantic search. Quotes and punctuation in queries delimit terms and are not forwarded as SQLite query syntax.

## SQLite index lifecycle

Search uses a temporary index in memory if no persistent index exists. Run `knowledge build` to persist the cache at `.eoc/knowledge.sqlite3`, beside the canonical `knowledge/` directory. Later searches synchronize that cache first. Content fingerprints include the body, metadata and relative path. Changed rows are updated, new rows inserted and no-longer-registered rows removed. A fingerprint tracks identity and does not establish semantic correctness.

The index stores derived lexical terms. Result bodies, metadata, and evidence come from the validated catalog. Keep `.eoc/` private to the checkout and out of version control and distributable archives. Move an unreadable cache aside before building a fresh copy. Searches can recover using a temporary index, and an explicit build will surface a cache error.

SQLite FTS5 supplies an inverted index for candidate retrieval when available. The fallback uses the same encoded token boundaries over an ordinary SQLite table. Both paths apply the same ranking. Use `--fallback` on `knowledge search` or `knowledge build` to exercise that path explicitly. FTS5 expressions are composed from normalized terms, and SQLite receives user-derived values as bound parameters. See the [SQLite FTS5 reference](https://sqlite.org/fts5.html).

## Measured Phase 2 catalog

Measured 31 documents on macOS arm64, Python 3.14.8 and SQLite 3.53.4.
The query was `purchase approval based on amount`, Odoo 20.0 Community,
limit five. Each mode ran 100 searches after one warmup against its own
temporary persisted index. The catalog was preloaded. Search times include
cache synchronization and ranking, excluding CLI process startup.

| Backend | Index bytes | Initial build ms | Search median ms | Search p95 ms |
| --- | ---: | ---: | ---: | ---: |
| FTS5 | 249,856 | 13.805 | 2.944 | 4.908 |
| Deterministic fallback | 98,304 | 5.718 | 2.869 | 5.541 |

Both ranked `EOC-KB-PUR-002` first. These are measurements for the small
shipped corpus on one machine, rather than a throughput target.

## Observe a changed source revision

Pass `--source-revision KEY=REV` with a key from the registry and an observed revision from the authorized target. Pass the option once per source if several revisions are known. For example, use `--source-revision "odoo-community=$ODOO_REVISION"` on `knowledge stale` after setting `ODOO_REVISION` from the actual authorized checkout. List, search, show and export accept the same observation option.

The override changes only the reported freshness for the command. A previously verified source can become stale and still have verified historical evidence. Use `--freshness CURRENT --verified-only` when both properties are needed. Enterprise-only functionality remains unverified unless the catalog contains evidence from sources authorized for that target.
