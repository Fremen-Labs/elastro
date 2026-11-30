# Elastro CLI live-test backlog

| Field | Value |
|---|---|
| Date | 2026-11-28 |
| Elastro | **1.14.0** pipx reinstall from local `main` (`8b44606`, Python 3.13.5) |
| Target cluster | Lima k3s `elastic-telemetry` ES 8.19.25 (`docker-cluster`, 2 nodes, **green**, 231 shards) |
| Access | Port-forward `127.0.0.1:9205` → `svc/elasticsearch:9200`; 0600 temp config from `elastic-credentials`. |
| Result | **95 CLI runs: 83 exit 0, 12 exit 2.** Scratch index `elastro-lima-20261128` created and force-deleted. Scratch datastream and `elastro-scratch-lima-20261128` template/policy cleaned up. Production coverage templates were not applied. |

Evidence: `/tmp/elastro-lima-matrix/results.jsonl`.

Manual operator runbook: `docs/cli_manual_test.md`. GUI UX uplift backlog: `docs/gui_ux_uplift_backlog.md`. Lima live-fire harness: `docs/cli_live_fire.md`. Live-fire report (1.14.3, 601 cases): `docs/cli_live_fire_report.md`.

---

## Live-fire (2026-11-30, 1.14.3)

601 cases against Lima: **592 PASS, 2 FAIL, 0 DETRIMENTAL, 7 SKIP**. Windtrap soak counts unchanged (1 009 895 / 12 / 14 770 / 123 / 1 152). Dashboard `windtrap-soak-tracking` still loads. Backup: `elastro-backups/windtrap-soak-20261130T003743Z/`.

| ID | Pri | Item |
|---|---|---|
| FIRE-1 | P1 | **Done in 1.14.4 (#172):** `doc bulk-delete --file` uncaught `JSONDecodeError` on a non-JSON ID list (traceback rc 1 on 1.14.3). Now `usage_error` rc 2. Confirm gate is correct for a JSON array (rc 2 off TTY). |
| FIRE-2 | P2 | `index close` / `open` / `update` and `datastream create` / `rollover` have no `--yes` gate. Live-fire proved them on scratch only. |
| FIRE-3 | P3 | Other CLI `json.load` paths traceback on bad JSON (signed off because the harness expected `{1,2}`). |

---

## Live results (2026-11-28)

### New issues

| ID | Pri | Item |
|---|---|---|
| ESQL-1 | P1 | `elastro -o json esql query` ignores root `-o` and prints a Rich query panel + table on stdout. Scripts cannot parse JSON. |
| ESQL-2 | P2 | `FROM * \| LIMIT 1` table is an unreadable wide empty grid. Cap table width or fall back to JSON. |
| DOC-1 | P1 | `doc delete` has `--dry-run` but no `--yes`. Non-interactive delete either aborts or (before the fix) ran without a confirm gate. Align with other mutations. |

### Cluster / expected (not code bugs)

- `health assess` score **59–64 warn**, 5–6 findings: `snapshots.verify.pre-upgrade-fs` (repo verify 500), `security.tls.plain_http` (HTTP port-forward), `cluster.block.indices` (10 APM/deprecation backing indices), `shards.oversharded`, `nodes.hotspot.heap_used_percent`. `--fail-on warn` exits 2; default `--fail-on fail` exits 0. HEAP-1: Lima heap 64 vs 15 is spread without pressure; require hottest ≥ `jvm_heap_warn_pct` (75).
- `coverage check --all` / `coverage report` exit 2 AND-gate (metricbeat / logs-filebeat* / metrics-metricbeat* absent). `--skip-absent` exits 0.
- `coverage check --service elasticsearch` exit 2, 0 docs (`service.name`).
- Confirm gates: `templates apply` without `--yes`, `cluster settings --enable-routing` without `--yes`.
- TTY wizards: `painless scaffold`, `ml init-job` exit 2.
- Usage: `snapshot list`, `index find`, `doc search` missing required args exit 2.
- Fleet JSON `{enabled:false}` exit 0; table exit 2.
- Scratch template apply `--yes` with `--index-pattern elastro-scratch-lima-*` succeeded; cleaned up.
- `doc search` after `doc index` returned 1 hit (refresh default works).

### Collector INFO on stderr

Health collectors still log INFO on stderr (not stdout). JSON score is on stdout. Noise, not a parse break.

---

## Historical (2026-11-20)

| Field | Value |
|---|---|
| Date | 2026-11-20 |
| Elastro | **1.14.0** installed from local `main` (`e092360`, pipx + Python 3.13.5) |
| Previous install | pipx `elastro-client` **1.13.1** |
| Target cluster | Lima k3s `elastic-telemetry` ES 8.19.25 (`docker-cluster`, 2 nodes, **green**, 247 shards) |
| Access | **LIMA-2:** `kubectl -n elastic-telemetry port-forward --address 127.0.0.1 svc/elasticsearch 9205:9200` (NodePort 30920 is not reachable from this Mac). Do not assume laptop `~/.elastic/config.yaml` matches the Lima `elastic-credentials` / `elastic-password` secret; tests used a 0600 temp config. |
| Result | **Live tests ran.** 54 CLI commands: **41 exit 0**, **13 non-zero**. Scratch index `elastro-cli-smoke-20261120` created and force-deleted. |

Evidence: `/tmp/elastro_lima_live.jsonl` (live) and `/tmp/elastro_cli_matrix.jsonl` (offline).

---

## Live results (2026-11-20, cluster up)

Access path that worked:

```bash
kubectl --kubeconfig ~/.kube/config-lima-k3s -n elastic-telemetry \
  port-forward --address 127.0.0.1 svc/elasticsearch 9205:9200
kubectl --kubeconfig ~/.kube/config-lima-k3s -n elastic-telemetry \
  port-forward --address 127.0.0.1 svc/kibana 5601:5601
```

ES: `elasticsearch-0`, cluster `docker-cluster`, version **8.19.25**, health **green**. Kibana `/api/status` **available**.

### Passed (exit 0)

`health status|nodes|shards|ilm|hotspots|lint|trends|report`, `health assess --feature apm`, `health assess --feature beats`, `health rollback list`, `coverage templates list`, `coverage templates apply --dry-run` (apm-traces, filebeat), `coverage check --pattern filebeat-*`, `coverage check --pattern traces-apm*`, `index list|find|create|exists|get|delete --dry-run|--force`, `doc index|get`, `ilm list|explain`, `template list`, `datastream list`, `cluster settings`, `security users|roles`, `tasks list`, `script list`, `snapshot repo list`, `ingest pipelines`, `utils health|templates|aliases`, `esql query 'FROM * | LIMIT 1'`, `daemon status`.

Scratch index create/index/get/delete worked end to end.

### Non-zero (classified)

| Command | rc | Classification |
|---|---|---|
| `health score` / `health assess` | 2 | **Expected FailOn.** Score 67, findings: `cluster.block.indices` (FAIL/critical), `shards.oversharded` (WARN), `security.tls.plain_http` (WARN). Cluster is green but Elastro degrades on a block + oversharding. |
| `health assess --feature disk` | 2 | **Bug (COV-6).** Score 47 FAIL. Output still includes `security.tls.plain_http`. `--feature disk` is not isolating to disk; it also looks worse than default assess (67). |
| `coverage templates apply apm-traces` (no `--yes`) | 2 | **Expected** confirm gate. Did not PUT. |
| `coverage check --all` | 2 | **Product/gate.** traces-apm* and filebeat-* have fresh docs; fails because `metricbeat-*`, `logs-filebeat*`, `metrics-metricbeat*` are absent on this cluster. `--all` is a full APM+Beats AND-gate. |
| `coverage check --service elasticsearch --window 24h` | 2 | **Bug (COV-7).** Matched 14 APM data streams by name, then 0 docs with `service.name=elasticsearch`. Wrong service for this cluster; also `--service` should not treat APM stream names as a hit if the term filter finds no docs. |
| `coverage report` | 2 | Follows `--all` failure + templates not applied (`applied: false` for elastro-* templates). |
| `coverage fleet status\|agents` | 2 | **Expected.** Fleet disabled in config. Still pings ES first (CLI-2). |
| `doc search INDEX --query '*'` | 2 | **Bug (CLI-8).** `--query` is not a flag (`Did you mean --term?`). Help/examples still show `--query` in some places. |
| `cluster allocation` | 1 | **Bug (CLI-9).** Green cluster with 0 unassigned shards: ES 400 `No shard was specified`. Should succeed with “nothing to explain” instead of exit 1. |
| `memory search` / `tools search` | 1 | **Bug (CLI-10).** Missing `agent_semantic_memory` / `flow_tools` raises raw `NotFoundError` stack + exit 1. Empty result would be correct on a cluster that does not use agent indices. |

### Coverage field-presence bug (COV-8)

On `coverage check --all`, a passing filebeat group reported:

`field_presence: service.name=0, host.name=35757 of 2 docs`

Two documents in the 15m window, but `host.name` agg count is 35757. The field-presence aggregations are not scoped to the same window/query as `doc_count`.

### `--feature apm` hides cluster FAILs

`health assess --feature apm` exited 0 with `overall_score: 100`, `findings: []`, while default assess still has `cluster.block.indices` FAIL. Filtering is working for APM-only view; operators can think the cluster is healthy. Document this, or keep global FAIL findings visible.

---

## P0 — Lima cluster access (updated)

The configured Elastro profile points at `http://localhost:9205`. Nothing is listening on `9200` or `9205`. `elastro health status` exits **1** with `Failed to connect to Elasticsearch (host unreachable)`.

Lima/k3s (second pass, cluster up):

| Probe | Result |
|---|---|
| lima-k3s kube API `https://192.168.0.179:6443` | up (401 without kubeconfig; kubectl works) |
| ES NodePort `192.168.0.179:30920` | **not reachable** from this Mac |
| `kubectl port-forward svc/elasticsearch 9205:9200` | works |
| Default `~/.elastic/config.yaml` | **HTTP 401** against Lima (password mismatch) |
| `limactl` / `~/.lima` | still not installed on this workstation |

**Access backlog (LIMA-2):** document port-forward + kube secret `elastic-credentials` / `elastic-password`. Do not rely on localhost:9205 without the forwarder, and do not assume the laptop Elastro profile password is the Lima password.

---

## Install notes

- `pipx install --force --python python3.13 .` from this repo succeeded. `elastro --version` → `1.14.0`. New group `coverage` is on `--help`.
- PyPI `elastro-client` **1.14.0** is published. `install.sh` / `pipx install elastro-client` install coverage and the fail-closed CLI.

---

## Observed without a cluster (resolved in 1.14.0)

The 122-command matrix below is historical (2026-11-20). These UX items shipped in follow-up PRs:

- **B1 / B4 / CLI-1 / CLI-2 / CLI-7:** `connect()` only in `require_client()`. `--help`, config, Fleet, dry-run, and missing-arg paths do not ping ES.
- **B2 / CLI-3:** ASCII header only for `-o table` on a TTY. JSON/YAML and `--help` have no banner.
- **B3 / CLI-4:** Connect logs host-only at DEBUG; no `basic_auth` tuples.
- **B5 / CLI-5:** `painless scaffold` non-TTY exits 2 without ES.
- **B6 / CLI-6:** `ilm start` / `ilm stop` take `--yes` / dry-run.
- **Fleet JSON:** disabled Fleet is `{enabled: false}` exit 0; table still exits 2.

---

## New coverage commands (1.14.0) — what we could prove offline

| Command | Offline result | Notes |
|---|---|---|
| `coverage templates list` | exit 0 | Lists `apm-traces`, `apm-metrics`, `filebeat-logs`, `metricbeat-metrics` |
| `coverage templates apply apm-traces --dry-run` | exit 0 | Prints ILM + template JSON; no PUT |
| `coverage templates apply apm-traces` (no `--yes`) | exit 2 | Confirm gate works |
| `coverage check --all` / `--service` / `--pattern` | exit 1 | Connect fail (needs ES) |
| `coverage report` | exit 1 | Connect fail |
| `coverage fleet status` | exit 0 JSON | `{enabled: false}` when unset; table still exits 2 |
| `coverage fleet agents` | exit 0 JSON | Same |

**Needs live ES:** check freshness/doc counts, report combined with health, `templates apply --yes` on a scratch cluster, `--feature apm` vs default assess SKIPPED, Fleet against a real Kibana URL.

---

## Full command matrix (122 runs)

- All `--help` exit **0**.
- Connect-fail live commands exit **1** (fail-closed): `health assess|status|score|nodes|shards|ilm|hotspots|lint|trends|report`, `index list`, `ilm list|start`, `template list`, `datastream list`, `cluster allocation|settings`, `security users|roles`, `tasks list`, `script list`, `snapshot repo list`, `memory search`, `tools search`, `telemetry ingest`, `esql query`, `ingest pipelines`, `utils health|templates|aliases`.
- Usage / confirm / TTY exit **2**: `ml init-job`, `memory prune`, `coverage templates apply` (no yes), `tasks cancel`, `script delete`, `cluster settings --enable-routing all`, `index find`, `snapshot list`, `doc search` (query parse or usage), `coverage fleet *`.
- Offline success exit **0**: `config list`, `coverage templates list|apply --dry-run`, `memory prune --dry-run`, `health rollback list`, `esql build -s logs-*`, `daemon status`.

`gui` was only `--help` (no server started). `daemon start` was not run.

---

## Inefficiencies

1. **Eager connect** on the root Click callback: wasted ping + ERROR log on help, Fleet, dry-run, config.
2. **ASCII art** on help (~4KB) and many error paths.
3. **Cold start** ~250ms per process (122 cmds ≈ 30s). Fine for humans; noisy for scripts that call `elastro` in a loop. Daemon fast-path exists only for `doc search`.
4. **Health assess** on a live cluster still runs the full collector set; `--feature apm` filters findings after the fact (by design). Live retest should measure duration.
5. **`ilm start`** is a one-shot mutation with no preview.

---

## Backlog (prioritized)

| ID | Pri | Item | Status |
|---|---|---|---|
| LIMA-1 | P0 | Kube API up. Keep a documented port-forward. | Done |
| LIMA-2 | P1 | Document `port-forward` + Lima secret vs laptop `config.yaml`. | Done (`docs/coverage.md`, `docs/cli_usage.md`) |
| REL-1 | P0 | Publish 1.14.0 to PyPI. | Done (`elastro-client` 1.14.0) |
| REL-2 | P0 | Publish 1.14.2 to PyPI (loopback TLS skip from #144). | Done (`elastro-client` 1.14.2) |
| REL-3 | P0 | Publish 1.14.3 to PyPI (ROLL-1 rollback `--yes`, SCRIPT-1 `script create --file`). | Done (`elastro-client` 1.14.3) |
| REL-4 | P0 | Publish 1.14.4 to PyPI (FIRE-1 `doc bulk-delete` JSON `usage_error`). | Done (`elastro-client` 1.14.4) |
| CLI-1 | P1 | Connect only in `require_client()`. | Done |
| CLI-2 | P1 | Skip ES connect for Fleet, templates list, dry-run apply, config. | Done |
| CLI-3 | P2 | No ASCII header on `--help` or JSON/YAML. | Done |
| CLI-4 | P2 | Connect logs: host only, DEBUG. | Done |
| CLI-5 | P2 | `painless scaffold` non-TTY → exit 2, no ES. | Done |
| CLI-6 | P2 | `ilm start` / `ilm stop` `--yes` / dry-run. | Done |
| CLI-7 | P3 | Missing-arg exit 2 must not ping ES. | Done |
| CLI-8 | P2 | `doc search --query`. | Done |
| CLI-9 | P2 | `cluster allocation` empty success on green cluster. | Done |
| CLI-10 | P2 | `memory`/`tools` search empty when agent indices missing. | Done |
| COV-1 | P1 | `--all` AND-gate (metricbeat patterns absent on Lima). | Done: default AND-gate kept; `--skip-absent` skips missing patterns |
| COV-2 | P1 | No production `templates apply --yes` on shared Lima. | Done: `--index-pattern` / `--template-name` scratch apply |
| COV-3 | P1 | `--feature apm`/`beats` keep cluster FAIL findings. | Done |
| COV-4 | P2 | `coverage report` does not write `elastro-health-audit`. | Done (`audit=False`) |
| COV-5 | P2 | Fleet live Kibana API-key test. | Done: env `ELASTRO_FLEET_*`; JSON disabled is `{enabled: false}` exit 0 |
| COV-6 | P1 | `--feature disk` must not include `security.tls`. | Done |
| COV-7 | P1 | `--service` must not treat stream names as coverage. | Done |
| COV-8 | P1 | `field_presence` scoped to the time window. | Done |
| TEST-1 | P2 | Gated live CLI smoke (`tests/integration/test_cli_live_smoke.py`). | Done |
| ESQL-1 | P1 | Root `-o json` ignored by `esql query`; Rich panel on stdout. | Done |
| ESQL-2 | P2 | Wide `FROM *` table unreadable; fall back to JSON when >16 columns. | Done |
| DOC-1 | P1 | `doc delete` needs `--yes` in non-interactive mode. | Done |
| LOG-1 | P2 | Health collector INFO floods stderr on every assess/score. CLI default WARNING; `-v` is INFO. | Done |
| DEPR-1 | P2 | `cluster.get_settings(include_defaults=True)` emits ElasticsearchWarning for deprecated xpack SSL keystore passwords on every health assess. Suppress that warning. | Done |
| BLK-1 | P2 | Index-level WARN HIGH on rolled-over `.ds-*` write-only blocks. Skip expected ILM write blocks. | Done |
| SHARD-1 | P2 | Overshard WARN on Elasticsearch system indices (`.async-search`, `.apm-*`). Skip names starting with `.`. | Done |
| SHARD-2 | P2 | Overshard WARN on Elastro-managed `elastro-health-*` indices (audit/history). Skip those prefixes; keep user indices like `gold-*`. | Done |
| SHARD-3 | P2 | Overshard WARN on empty 0-doc write indices (`gold-flight-ts-000014`, `gold-device-latest`, 249b). Skip `docs=0`; keep small indices that have documents. | Done |
| SNAP-1 | P2 | Snapshot verify 500/transport on leftover fs repos was HIGH. Demote to MEDIUM. | Done |
| TLS-1 | P2 | `security.tls.plain_http` HIGH on `http://127.0.0.1` Lima port-forward. Skip loopback HTTP. | Done |
| HEAP-1 | P2 | Heap hotspot WARN when spread ≥30 even if hottest node is below `jvm_heap_warn_pct` (Lima 64 vs 15). Require hottest ≥75%. | Done |
| DOC-2 | P2 | `doc bulk-delete` needs `--yes` in non-interactive mode. | Done |
| SHARD-4 | P2 | Overshard WARN count used the first 50 cat.shards rows, then dropped `.` / `elastro-health-*` from that slice, so Lima under-counted user overshards (4 instead of 12). Filter skippable indices before the serialized cap. | Done |
| DOC-3 | P2 | `docs/commands_reference.md` described `health rollback --id` but the CLI is `rollback list` / `rollback apply --id`. | Done |
| DOC-4 | P2 | `docs/commands_reference.md` invented `config profile`, `datastream exists/stats`, and `rag ingest-repo` / `update-file`. Align with the CLI: `config init/list/get/set`, `datastream rollover`, `rag ingest` / `rag update`, plus missing `doc bulk-delete`, `health fix` / `ilm` / `trends`, and `index fix`. | Done |
| DOC-5 | P2 | GUI `CLIDocs.vue` health section omitted `health fix` and `rollback list` / `rollback apply --id`. Cluster settings and `tasks cancel` examples were missing `--yes`. | Done |
| SNAP-2 | P2 | `snapshot restore` wizard printed list failures and returned exit 0. Exit 1 via `exit_from_exception`. | Done |
| RAG-1 | P3 | Duplicate `ElasticsearchClient` / `GraphRAGManager` imports in `elastro/cli/commands/rag.py` (ruff F811). | Done |
| DOC-6 | P2 | `docs/commands_reference.md` invented `ilm wizard`. The CLI is `ilm create NAME` (wizard when no `--file`). Document `ingest pipeline wizard/create/delete`. Historical plan rollback examples now point at `rollback list` / `rollback apply --id`. | Done |
| SNAP-3 | P2 | README/GUI advertised `snapshot restore REPO SNAP --indices ...` but restore had no `--indices` and always prompted. Add `--indices` / `--yes` / rename flags; TTY wizard only when repo/snapshot omitted. | Done |
| SNAP-4 | P2 | `snapshot delete` and `snapshot repo delete` used `click.confirm` with no `--yes`, so non-interactive deletes could not confirm. | Done |
| DEL-1 | P2 | `index/datastream/template/ilm/utils` deletes used `click.confirm` without `--yes`, so off-TTY callers could not confirm. Add `--yes` (keep `--force`); use `confirm_or_exit`. | Done |
| INGEST-1 | P2 | `ingest pipeline delete` had `--yes` but used Rich `Confirm.ask` with no TTY check, so off-TTY callers without `--yes` did not exit 2. Use `confirm_or_exit`. | Done |
| DOC-7 | P2 | `docs/cli_usage.md` advertised `doc delete` / `doc bulk-delete` without `--yes`. `commands_reference.md` omitted `--yes` on index/datastream/template/ilm/utils deletes. | Done |
| WIZ-1 | P2 | Remaining TTY wizards (`index wizard`, `template wizard`, `ilm create` without `--file`, `config init`, `ingest pipeline wizard`) lacked a shared exit-2 TTY gate. `ingest pipeline wizard` already checked TTY but exited 1. | Done |
| DOC-8 | P2 | GUI `CLIDocs.vue` omitted `ingest pipeline create/delete` (`--yes` off TTY) and did not mark `config init` / `index wizard` / `template wizard` as TTY. | Done |
| DOC-9 | P2 | README, `cli_usage.md`, `getting_started.md`, and `commands_reference.md` still advertised `config init` / `template wizard` / `ilm create` without a TTY note after WIZ-1. | Done |
| WIZ-2 | P2 | Deprecated `index fix` still ran `run_health_fix(interactive=True)` with Rich `Confirm.ask` and no TTY gate, so off-TTY callers could not exit 2 before connecting. | Done |
| DOC-10 | P2 | Wizard `--help` for `config init`, `index wizard`, `template wizard`, `ilm create`, `ml init-job`, `painless scaffold`, and `snapshot restore` omitted TTY after WIZ-1. Ingest pipeline wizard already said TTY. | Done |
| FIX-1 | P2 | `health fix` / `assess --fix` set `interactive=True` whenever `--yes`/`--dry-run` were absent, so off-TTY callers hit Rich `Confirm.ask` instead of the non-interactive `--yes` block. | Done |
| ROLL-1 | P2 | `health rollback apply` set `interactive=not dry_run` with no confirm fn, so apply skipped (`default=False`) instead of restoring. Add `--yes` via `confirm_or_exit`; executor stays non-interactive. | Done |
| SCRIPT-1 | P2 | `script create` without `--file` fell through to `input()` (or `--interactive` `$EDITOR`) with no TTY gate, so off-TTY callers could hang. Require `--file` off TTY. | Done |

---

## Live retest checklist (when Lima answers)

```bash
elastro --version   # 1.14.4
elastro -o json health status
elastro -o table health assess
elastro health assess --feature disk
elastro health assess --feature apm
elastro health assess --feature beats
elastro coverage templates list
elastro coverage templates apply apm-traces --dry-run
# only on a scratch cluster:
elastro coverage templates apply apm-traces --yes
elastro coverage check --all
elastro coverage check --service <name> --window 15m
elastro -o json coverage report
elastro index list
elastro ilm list
elastro template list
elastro datastream list
elastro cluster settings
elastro security users
elastro tasks list
elastro snapshot repo list
```

Do not run `index delete`, `doc delete`, `snapshot restore`, or `ilm delete` against the shared Lima cluster without an explicit scratch prefix.
