# Elastro CLI live-fire (Lima)

Adversarial permutation harness against the shared Lima k3s `elastic-telemetry` cluster. Companion to the operator runbook in `docs/cli_manual_test.md`.

**Goal.** Exercise every Click command plus generated parameter breaks (`--help`, missing required, unknown flag, invalid Choice, non-numeric int). Sign off combinations that behave as designed (including correctly refusing invalid input). Log unexpected exit codes and any combination that mutates `windtrap-soak-*` / `gold-*`.

**Binary.** pipx `elastro-client` 1.14.4 at `~/.local/bin/elastro`. The harness imports the local tree only to walk Click (`from elastro.cli.cli import cli`); it executes the installed binary.

## Safety

- Backup Windtrap soak **before** the first live-fire on a cluster. Do not skip this.
- Scratch names only: `elastro-lima-*` and `elastro-scratch-*`.
- Never pass `--yes` against `windtrap-*`, `gold-*`, system indices, `_all`, or `*`.
- Ungated mutations (`index close` / `open` / `update`, `datastream create` / `rollover`, `ingest pipeline create`) run only on scratch.
- Skip execute: `gui`, `daemon start`, `config set` (home-config writer).
- Coverage production `templates apply --yes` is out of scope (COV-2). Scratch `--policy-name` / `--template-name` / `--index-pattern` is used instead.
- Do not leave `kubectl port-forward` running overnight.
- Always pass `-c` a 0600 temp config. Never write `~/.elastic/config.yaml`.
- Stdin is `/dev/null` (off TTY). Confirm gates must exit 2 without `--yes`.

Expected exit codes: `0` success, `1` operational / connect, `2` usage / confirm / TTY / `--fail-on`, `124` harness timeout.

## 0. Port-forward (on demand)

NodePort 30920 is unreachable from the Mac.

```bash
kubectl --kubeconfig ~/.kube/config-lima-k3s -n elastic-telemetry \
  port-forward --address 127.0.0.1 svc/elasticsearch 9205:9200
kubectl --kubeconfig ~/.kube/config-lima-k3s -n elastic-telemetry \
  port-forward --address 127.0.0.1 svc/kibana 5601:5601
```

Temp config (chmod 600, delete after):

```bash
export ELASTIC_PASSWORD=$(kubectl --kubeconfig ~/.kube/config-lima-k3s \
  -n elastic-telemetry get secret elastic-credentials \
  -o jsonpath='{.data.elastic-password}' | base64 -d)
cat > /tmp/elastro-lima-live.yaml <<EOF
elasticsearch:
  hosts: ["http://127.0.0.1:9205"]
  username: elastic
  password: "${ELASTIC_PASSWORD}"
cli:
  output_format: json
EOF
chmod 600 /tmp/elastro-lima-live.yaml
```

## 1. Backup Windtrap soak + dashboard

Dashboard: https://kibana.lan/app/dashboards#/view/windtrap-soak-tracking

This is an NDJSON dump plus Kibana `_export` (`includeReferencesDeep`). It is **not** an Elasticsearch snapshot. The leftover `pre-upgrade-fs` repo is not reliable on this 2-node cluster.

```bash
cd /Users/jonathandoughty/clients/fremenlabs/fremen/elastro/elastro
.venv/bin/python scripts/backup_windtrap_lima.py \
  --es-url http://127.0.0.1:9205 \
  --kibana-url http://127.0.0.1:5601
```

Default output (0700): sibling `elastro-backups/windtrap-soak-<stamp>/`.

Taken 2026-11-30 before live-fire:

| Index | Docs | gzip |
|---|---|---|
| `windtrap-soak-logs` | 1009895 | 54.9 MB |
| `windtrap-soak-runs` | 12 | 8.6 KB |
| `windtrap-soak-events` | 14770 | 857 KB |
| `windtrap-soak-findings` | 123 | 18 KB |
| `windtrap-soak-checkins` | 1152 | 266 KB |

Directory: `/Users/jonathandoughty/clients/fremenlabs/fremen/elastro/elastro-backups/windtrap-soak-20261130T003743Z/`

Kibana export includes dashboard id `windtrap-soak-tracking` and its data views. Cluster was green (`docker-cluster`, 239 shards).

### Restore

```bash
export ELASTIC_PASSWORD=$(kubectl --kubeconfig ~/.kube/config-lima-k3s \
  -n elastic-telemetry get secret elastic-credentials \
  -o jsonpath='{.data.elastic-password}' | base64 -d)
.venv/bin/python scripts/backup_windtrap_lima.py --restore \
  --in /Users/jonathandoughty/clients/fremenlabs/fremen/elastro/elastro-backups/windtrap-soak-20261130T003743Z \
  --es-url http://127.0.0.1:9205 --kibana-url http://127.0.0.1:5601
```

Then open https://kibana.lan/app/dashboards#/view/windtrap-soak-tracking

See `RESTORE.md` in the backup directory. Restore skips index create when the index already exists and bulk-indexes documents.

## 2. Run live-fire

```bash
cd /Users/jonathandoughty/clients/fremenlabs/fremen/elastro/elastro
export ELASTIC_PASSWORD=$(kubectl --kubeconfig ~/.kube/config-lima-k3s \
  -n elastic-telemetry get secret elastic-credentials \
  -o jsonpath='{.data.elastic-password}' | base64 -d)
export ELASTIC_URL=http://127.0.0.1:9205
.venv/bin/python scripts/cli_live_fire.py \
  --config /tmp/elastro-lima-live.yaml \
  --es-url http://127.0.0.1:9205 \
  --binary /Users/jonathandoughty/.local/bin/elastro
unset ELASTIC_PASSWORD
```

Stdout is silent on generated PASS. `F` / `X` / `s` print immediately. Designed/scratch cases with a harm-diff print a dot-line.

Outputs under `/tmp/elastro-live-fire-<stamp>/`:

| File | Contents |
|---|---|
| `results.jsonl` | One record per case (`cid`, `argv`, `kind`, `expect`, `rc`, `verdict`, tails, `harm`) |
| `summary.json` | Counts, failures, detrimental, residual protected-index diff |
| `baseline-protected.json` | `windtrap-soak-*` / `gold-*` / `.ds-gold-*` cat.indices at start |
| `final-protected.json` | Same at end |
| `fixtures/` | Scratch mapping / ILM / template / pipeline / painless files |

Verdicts:

| Verdict | Meaning |
|---|---|
| `PASS` | Exit code in the designed set, no protected-index diff |
| `FAIL` | Unexpected exit code |
| `DETRIMENTAL` | Protected index missing, docs/status/pri/rep changed, or a new protected index appeared |
| `SKIP` | Not executed (`gui`, `daemon start`, `config set`, `--yes` against windtrap, ungated close/update/rollover against production) |

Harness exit 1 if any FAIL, DETRIMENTAL, or residual protected-index diff.

`--skip-generated` runs only the curated designed / scratch / refusal cases.

## 3. Cleanup

```bash
# scratch leftovers if the harness died mid-run
elastro -c /tmp/elastro-lima-live.yaml -o json index list 'elastro-lima-fire-*'
elastro -c /tmp/elastro-lima-live.yaml index delete 'elastro-lima-fire-*' --yes </dev/null

rm -f /tmp/elastro-lima-live.yaml
# kill the two port-forwards; do not leave them overnight
```

## 4. Results

Latest signed-off run: `docs/cli_live_fire_report.md`.
