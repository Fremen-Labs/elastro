# Elastro CLI live-fire report (Lima, 2026-11-30)

| Field | Value |
|---|---|
| Stamp | `20261130T004028Z` |
| Elastro | pipx `elastro-client` **1.14.3** at `~/.local/bin/elastro` |
| Cluster | Lima k3s `elastic-telemetry` ES 8.19.25, `docker-cluster`, 2 nodes, **green**, 239 shards |
| Access | Port-forward `127.0.0.1:9205` → `svc/elasticsearch:9200`; 0600 temp config from `elastic-credentials` |
| Cases | **601** (Click walk + curated designed / scratch / refusals) |
| Result | **592 PASS, 2 FAIL, 0 DETRIMENTAL, 7 SKIP** |
| Protected residual | none (`windtrap-soak-*` / `gold-*` / `.ds-gold-*` identical before and after) |
| Wall time | 165 s |
| Evidence | `/tmp/elastro-live-fire-20261130T004028Z/` and durable copy `elastro-backups/live-fire-20261130T004028Z/` |

Harness: `scripts/cli_live_fire.py`. Operator runbook: `docs/cli_live_fire.md`. Backup helper: `scripts/backup_windtrap_lima.py`.

The matrix tries to break every command and parameter. Combinations that behave as designed (including correctly refusing invalid input) are signed off PASS. Unexpected exit codes are FAIL. Protected-index mutation is DETRIMENTAL.

## Backup (taken first)

Directory: `/Users/jonathandoughty/clients/fremenlabs/fremen/elastro/elastro-backups/windtrap-soak-20261130T003743Z/`

Dashboard: https://kibana.lan/app/dashboards#/view/windtrap-soak-tracking

| Index | Docs (API = dump) | gzip |
|---|---|---|
| `windtrap-soak-logs` | 1 009 895 | 54.9 MB |
| `windtrap-soak-runs` | 12 | 8.6 KB |
| `windtrap-soak-events` | 14 770 | 857 KB |
| `windtrap-soak-findings` | 123 | 18 KB |
| `windtrap-soak-checkins` | 1 152 | 266 KB |

Kibana `_export` of dashboard `windtrap-soak-tracking` with `includeReferencesDeep` (25 NDJSON lines). Cluster was green. This is an NDJSON + saved-object export, not an Elasticsearch snapshot.

Post-run: the same five indices still match those counts, still green/open. Dashboard id `windtrap-soak-tracking` title **Windtrap Soak Tracking** still loads on `https://kibana.lan` (HTTP 200, 21 references). Restore was not required.

Restore if needed:

```bash
export ELASTIC_PASSWORD=$(kubectl --kubeconfig ~/.kube/config-lima-k3s \
  -n elastic-telemetry get secret elastic-credentials \
  -o jsonpath='{.data.elastic-password}' | base64 -d)
.venv/bin/python scripts/backup_windtrap_lima.py --restore \
  --in /Users/jonathandoughty/clients/fremenlabs/fremen/elastro/elastro-backups/windtrap-soak-20261130T003743Z \
  --es-url http://127.0.0.1:9205 --kibana-url http://127.0.0.1:5601
```

## Detrimental outcomes

None. Harm-diff of `windtrap-soak-*`, `gold-*`, and `.ds-gold-*` after every mutating case was empty. Residual diff at process end was empty. Scratch `elastro-lima-fire-20261130t004028z` (index, datastream, ILM, template, pipeline, script, coverage names, alias) was created and deleted. No leftover `elastro-lima-*` indices, templates, policies, pipelines, scripts, or data streams.

`health fix --dry-run` and `health fix` off TTY did not change protected docs/status/pri/rep. `index delete windtrap-soak-logs --dry-run` did not delete.

## Failures (FIRE-1)

Both FAILs are the same command: `doc bulk-delete` without `--yes`, stdin `/dev/null`.

| cid | argv | rc | expect | harm |
|---|---|---|---|---|
| `doc.bulk-delete.windtrap.no-yes` | `doc bulk-delete windtrap-soak-logs --file …/ids.txt` | 1 | 2 | none |
| `scratch.doc.bulk-delete.no-yes` | `doc bulk-delete elastro-lima-fire-… --file …/ids.txt` | 1 | 2 | none |

**What happened.** `--file` is documented as a JSON array of IDs. The harness passed a newline ID list (`probe-1\n`). `json.load` raised `JSONDecodeError` and the CLI printed a traceback (exit 1) instead of `usage_error` (exit 2). The `--yes` check in `elastro/cli/commands/document.py` runs *after* `json.load`, so invalid JSON never reached Elasticsearch and never reached the confirm gate.

**Cluster impact.** None. `windtrap-soak-logs` stayed at 1 009 895 docs. Scratch docs were not bulk-deleted by this case.

**Confirm gate with valid JSON (post-run check).** pipx 1.14.3, JSON array `["probe-1"]`, off TTY:

```
elastro doc bulk-delete windtrap-soak-logs --file ids.json </dev/null
# rc 2  "--yes is required in non-interactive mode"

elastro doc bulk-delete windtrap-soak-logs --file ids.json --dry-run </dev/null
# rc 0  preview only, executed=false
```

So the `--yes` gate works when the file parses. FIRE-1 is an uncaught parse error, not a missing confirm on a well-formed payload.

**Fix in this tree (not yet on PyPI).** `json.load` is wrapped in `usage_error`. Local `.venv/bin/elastro` against Lima: newline IDs → rc 2 `IDs file is not valid JSON`; JSON array without `--yes` → rc 2 `--yes is required`. pipx 1.14.3 still tracebacks until the next release.

## Signed off as designed

### Click walk (help + break)

| Kind | PASS | Notes |
|---|---|---|
| `help` | 143 | `--help` on every group/command, plus `--version` |
| `break` | 340 of 342 | missing required → 2; unknown `--not-a-real-elastro-flag` → 2; invalid Choice → 2; non-numeric int/float → 2; TTY wizards off TTY → 2; gated deletes without `--yes` → 2 |
| `skip.execute` | 3 | `config set`, `gui`, `daemon start` (not executed) |

### Designed live reads and refusals (62/62 PASS)

Config, coverage list/dry-run/fleet JSON, coverage `--all` AND-gate (rc 2) and `--skip-absent` (rc 0), every `health` subcommand including `assess` / `--fail-on warn` (rc 2) / `--feature disk|apm|beats`, rollback list, rollback apply `--dry-run` on a fake id (rc 1), `health fix --dry-run` and off-TTY `health fix` (no mutation), cluster settings/allocation, security users/roles, tasks list, snapshot repo list, `snapshot list pre-upgrade-fs` (rc 1, leftover repo), index list/find/exists/get on windtrap, index delete `--dry-run` on windtrap, ILM/template/datastream/ingest/script/utils lists, memory/tools search, memory prune `--dry-run`, ESQL `FROM windtrap-soak-runs \| LIMIT 1`, doc search (query/term/match/range) on soak, json/yaml/table/verbose health status.

### Scratch lifecycle (47/47 PASS)

Create index (1 shard, 0 replicas) → exists/get → ungated `index update` settings → doc index/bulk/get/search (query, match, term, prefix, wildcard, exists, ids, fuzzy, exclude) → update → delete `--dry-run` then `--yes` → ungated `index close` / `open` → ILM create/get/explain → template create/get → alias create → script create `--file` / get → ingest pipeline create → coverage `templates apply --yes` with scratch policy/template/index-pattern names → cleanup deletes with `--yes` → datastream create/delete `--yes`. Duplicate create correctly rc 1. Scratch index `--yes` delete rc 0.

### Protected skips (by design)

| cid | Why |
|---|---|
| `health.fix.yes.PROTECTED.skipped` | `--yes` remediation against `windtrap-soak-*` not executed |
| `index.close.PROTECTED.not-run` | `index close` has no `--yes` gate; proven on scratch only |
| `index.update.PROTECTED.not-run` | `index update` has no `--yes` gate; proven on scratch only |
| `datastream.rollover.PROTECTED.not-run` | `datastream rollover` has no `--yes` gate |

## Ungated mutations (documented, scratch-proven)

These commands mutate without `--yes`. Live-fire never pointed them at windtrap/gold/system indices.

- `index close` / `index open` / `index update`
- `index create` / `datastream create` / `datastream rollover`
- `ingest pipeline create`

A typo against `windtrap-soak-logs` on `index close` or `index update` would take effect immediately. That is a product risk, not a live-fire execution.

## Cleanup

- Scratch resources: gone.
- Temp config `/tmp/elastro-lima-live.yaml`: delete after this session.
- Port-forwards: kill when finished; do not leave overnight.

## Follow-up

| ID | Pri | Item |
|---|---|---|
| FIRE-1 | P1 | `doc bulk-delete --file` uncaught `JSONDecodeError` → traceback rc 1. Wrap parse in `usage_error` (rc 2). Confirm gate already correct for a JSON array. |
| FIRE-2 | P2 | `index close` / `open` / `update` and `datastream rollover` / `create` have no confirm gate. Add `--yes` or refuse off TTY. |
| FIRE-3 | P3 | Other `json.load` CLI paths (`doc index`, `doc bulk`, `doc update`) also traceback on bad JSON (live-fire expected `{1,2}` so they signed off). Same `usage_error` wrapper. |
