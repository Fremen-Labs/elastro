# Elastro CLI manual test (1.14.4)

Copy-paste runbook for this MacBook against the shared Lima k3s `elastic-telemetry` cluster (ES 8.19.25). Run the blocks in order. Tick the checkboxes as you go.

Related: `docs/cli_lima_test_backlog.md`, `docs/cli_live_fire.md`, `docs/cli_usage.md`, `docs/health_commands.md`.

## Safety

- Scratch names only: `elastro-lima-*` and `elastro-scratch-*`.
- Do not apply production coverage templates with `--yes` on this cluster.
- Do not delete, close, or fix `gold-*`, `.` system indices, or leftover snapshot repos (`pre-upgrade-fs`).
- Do not leave `kubectl port-forward` running overnight.
- Delete the temp config when finished (it holds the Lima password).
- Off-TTY checks use `</dev/null` so Click sees a non-TTY stdin even in this terminal.

Expected exit codes: `0` success, `1` operational / connect error, `2` usage / confirm / TTY / failed coverage or `--fail-on`.

## 0. Confirm the binary

```bash
which elastro
elastro --version
python3.13 --version
```

Expect `~/.local/bin/elastro` and `elastro-client, version 1.14.4`. Default `python3` on this Mac can be 3.14; the package needs 3.10–3.13.

## 1. Offline gates (no cluster)

These must work with Elasticsearch down. They also must not hang waiting for a prompt.

```bash
# Help and config (exit 0)
elastro --help >/dev/null; echo help:$?
elastro health --help >/dev/null; echo health_help:$?
elastro -o json config list; echo config_list:$?
elastro health rollback list; echo rollback_list:$?
elastro -o json coverage templates list >/dev/null; echo templates_list:$?
elastro coverage templates apply apm-traces --dry-run >/dev/null; echo apply_dry:$?
elastro daemon status; echo daemon:$?
```

Expect all of the above `0`. JSON/YAML must not print the ASCII banner.

```bash
# Off-TTY confirm / file / wizard gates (exit 2)
elastro script create elastro-lima-gate </dev/null; echo script_create:$?
elastro script create elastro-lima-gate --interactive </dev/null; echo script_interactive:$?
elastro health rollback apply --id rb-does-not-exist </dev/null; echo rollback_yes:$?
elastro index delete elastro-lima-gate </dev/null; echo index_delete:$?
elastro doc delete elastro-lima-gate doc-1 </dev/null; echo doc_delete:$?
elastro coverage templates apply apm-traces </dev/null; echo apply_yes:$?
elastro config init </dev/null; echo config_init:$?
elastro index wizard </dev/null; echo index_wizard:$?
elastro template wizard </dev/null; echo template_wizard:$?
elastro ilm create elastro-lima-gate </dev/null; echo ilm_create:$?
elastro ingest pipeline wizard </dev/null; echo ingest_wizard:$?
elastro ml init-job </dev/null; echo ml_init:$?
elastro painless scaffold </dev/null; echo painless:$?
elastro index fix </dev/null; echo index_fix:$?
```

Expect every line `2`. None of them should wait for `input()`, `$EDITOR`, or Rich `Confirm.ask`.

`--dry-run` skips the confirm gate:

```bash
elastro health rollback apply --id rb-does-not-exist --dry-run </dev/null; echo rollback_dry:$?
elastro index delete elastro-lima-gate --dry-run </dev/null; echo index_dry:$?
elastro doc delete elastro-lima-gate doc-1 --dry-run </dev/null; echo doc_dry:$?
```

`rollback apply --dry-run` still needs a real snapshot to succeed (operational `1` is OK for a fake id). `index`/`doc` dry-run should be `0` and print a preview.

Missing args (exit 2, no ES ping):

```bash
elastro index find </dev/null; echo find:$?
elastro snapshot list </dev/null; echo snap_list:$?
elastro doc search </dev/null; echo search:$?
```

## 2. Lima port-forward and temp config

NodePort 30920 is not reachable from the Mac. Laptop `~/.elastic/config.yaml` 401s against Lima.

```bash
kubectl --kubeconfig ~/.kube/config-lima-k3s -n elastic-telemetry \
  port-forward --address 127.0.0.1 svc/elasticsearch 9205:9200
```

Leave that running in a **separate** terminal. In the test terminal:

```bash
curl -fsS -o /dev/null --max-time 5 http://127.0.0.1:9205 && echo pf_up
```

Expect `pf_up`. Then write a 0600 config (do not `echo` the password):

```bash
CFG=/tmp/elastro-lima-manual.yaml
PASS=$(kubectl --kubeconfig ~/.kube/config-lima-k3s -n elastic-telemetry \
  get secret elastic-credentials -o jsonpath='{.data.elastic-password}' | base64 -d)
umask 077
cat > "$CFG" <<EOF
elasticsearch:
  hosts:
    - http://127.0.0.1:9205
  timeout: 30
  retry_on_timeout: true
  max_retries: 3
  verify_certs: false
  auth:
    type: basic
    username: elastic
    password: ${PASS}
cli:
  output_format: json
  verbose: false
EOF
chmod 600 "$CFG"
unset PASS
export CFG
elastro -c "$CFG" config get elasticsearch.hosts
```

Expect `["http://127.0.0.1:9205"]` (or a YAML list of that host). Password must stay masked in `elastro -c "$CFG" config list`.

Use `-c "$CFG"` on every live command below so the laptop profile is not used.

## 3. Read-only live

```bash
elastro -c "$CFG" -o json utils health
elastro -c "$CFG" -o json health status
elastro -c "$CFG" -o json health nodes
elastro -c "$CFG" -o json health shards
elastro -c "$CFG" -o json health ilm
elastro -c "$CFG" -o json health hotspots
elastro -c "$CFG" -o json health lint
elastro -c "$CFG" -o table health assess
elastro -c "$CFG" health assess --feature disk
elastro -c "$CFG" health assess --feature apm
elastro -c "$CFG" health assess --feature beats
elastro -c "$CFG" -o json health rollback list
elastro -c "$CFG" -o json coverage templates list
elastro -c "$CFG" coverage templates apply apm-traces --dry-run
elastro -c "$CFG" coverage check --all --skip-absent
elastro -c "$CFG" index list
elastro -c "$CFG" -o json ilm list
elastro -c "$CFG" -o json template list
elastro -c "$CFG" -o json datastream list
elastro -c "$CFG" -o json cluster settings
elastro -c "$CFG" -o json cluster allocation
elastro -c "$CFG" -o json security users
elastro -c "$CFG" -o json tasks list
elastro -c "$CFG" -o json snapshot repo list
elastro -c "$CFG" -o json ingest pipelines
elastro -c "$CFG" -o json script list
elastro -c "$CFG" -o json esql query 'FROM * | LIMIT 1'
```

Expect:

| Command | rc | Notes |
|---|---|---|
| `utils health` / `health status` | 0 | Cluster is green |
| `health assess` (default `--fail-on fail`) | 0 | WARNs do not fail the default gate |
| `health assess --fail-on warn` | 2 | Lima still has WARNs |
| `coverage check --all` | 2 | AND-gate; metricbeat / filebeat patterns absent |
| `coverage check --all --skip-absent` | 0 | |
| `coverage templates apply` without `--yes` | 2 | confirm gate |
| `esql query` with `-o json` on the root | 0 | JSON on stdout, no Rich panel |

Known cluster-state WARNs (not CLI bugs): leftover `pre-upgrade-fs` snapshot verify, tiny `gold-*` / `windtrap-soak-*` overshards. Do not skip those names in the product.

JSON health score is on stdout. Collector logs stay on stderr. Default log level is WARNING; `-v` is INFO.

```bash
elastro -c "$CFG" health assess --fail-on warn; echo fail_on_warn:$?
elastro -c "$CFG" coverage check --all; echo coverage_all:$?
```

## 4. Scratch index + documents

```bash
STAMP=$(date +%Y%m%d-%H%M%S)
INDEX="elastro-lima-manual-${STAMP}"
export INDEX
echo "scratch index: $INDEX"

elastro -c "$CFG" index create "$INDEX" --shards 1 --replicas 0
elastro -c "$CFG" index exists "$INDEX"
elastro -c "$CFG" -o json index get "$INDEX"

echo '{"probe":"elastro-lima-manual","n":1}' \
  | elastro -c "$CFG" doc index "$INDEX" --id probe-1
elastro -c "$CFG" doc get "$INDEX" probe-1
elastro -c "$CFG" doc search "$INDEX" --query 'probe:elastro-lima-manual'
elastro -c "$CFG" -o json doc delete "$INDEX" probe-1 --dry-run
elastro -c "$CFG" doc delete "$INDEX" probe-1 --yes
elastro -c "$CFG" -o json index delete "$INDEX" --dry-run
elastro -c "$CFG" index delete "$INDEX" --yes
elastro -c "$CFG" index exists "$INDEX"
```

Expect create/index/get/search `0`, one hit after index (refresh defaults on), dry-run delete `0` with a preview, `--yes` delete `0`, final `exists` false.

Off TTY, the same deletes without `--yes` must be `2`:

```bash
# recreate briefly, then prove the gate, then clean up
elastro -c "$CFG" index create "$INDEX" --shards 1 --replicas 0
echo '{"probe":"gate"}' | elastro -c "$CFG" doc index "$INDEX" --id gate-1
elastro -c "$CFG" doc delete "$INDEX" gate-1 </dev/null; echo doc_delete_tty:$?
elastro -c "$CFG" index delete "$INDEX" </dev/null; echo index_delete_tty:$?
elastro -c "$CFG" doc delete "$INDEX" gate-1 --yes
elastro -c "$CFG" index delete "$INDEX" --yes
```

Expect the two `</dev/null` lines `2`, then the `--yes` cleanup `0`.

## 5. Scripts (SCRIPT-1)

```bash
SCRIPT_ID="elastro-lima-manual-${STAMP}"
SCRIPT_FILE=/tmp/elastro-lima-manual.painless
printf '%s\n' 'ctx._source.n += 1;' > "$SCRIPT_FILE"

elastro -c "$CFG" script create "$SCRIPT_ID" </dev/null; echo script_off_tty:$?
elastro -c "$CFG" script create "$SCRIPT_ID" --file "$SCRIPT_FILE"
elastro -c "$CFG" script get "$SCRIPT_ID"
elastro -c "$CFG" script delete "$SCRIPT_ID" </dev/null; echo script_delete_gate:$?
elastro -c "$CFG" script delete "$SCRIPT_ID" --yes
rm -f "$SCRIPT_FILE"
```

Expect create without `--file` `2`, create with `--file` `0`, delete without `--yes` `2`, delete `--yes` `0`.

## 6. Health rollback (ROLL-1)

```bash
elastro -c "$CFG" health rollback apply --id rb-does-not-exist </dev/null; echo rb_gate:$?
elastro -c "$CFG" health rollback apply --id rb-does-not-exist --dry-run; echo rb_dry:$?
```

Expect `--yes` missing off TTY → `2`. `--dry-run` on a missing id is operational (`1`) or a dry-run preview (`0`); it must not prompt.

Do **not** run `health rollback apply --yes` against a real snapshot unless you created that snapshot in this session on a scratch index.

`health fix --dry-run` is safe. `health fix --yes` mutates the shared cluster — skip it here.

```bash
elastro -c "$CFG" health fix --dry-run
```

## 7. Coverage scratch apply (optional)

Skip unless you want to exercise `--yes` on a **named scratch** template. Production `apm-traces` / filebeat / metricbeat apply is out of scope (COV-2).

```bash
POLICY="elastro-scratch-lima-manual-${STAMP}"
TEMPLATE="elastro-scratch-lima-manual-${STAMP}"
PATTERN="elastro-scratch-lima-manual-${STAMP}-*"

elastro -c "$CFG" coverage templates apply apm-traces \
  --yes \
  --policy-name "$POLICY" \
  --template-name "$TEMPLATE" \
  --index-pattern "$PATTERN"

elastro -c "$CFG" template delete "$TEMPLATE" --yes
elastro -c "$CFG" ilm delete "$POLICY" --yes
```

## 8. TTY wizards (interactive, skip if you are piping)

These require a real terminal. Off TTY they already exited 2 in section 1. On TTY they open prompts — Ctrl-C is fine; do not deploy recipes onto `gold-*`.

- `elastro config init`
- `elastro index wizard`
- `elastro template wizard`
- `elastro ilm create NAME` (no `--file`)
- `elastro ingest pipeline wizard`
- `elastro ml init-job`
- `elastro painless scaffold`
- `elastro snapshot restore` (omit repo/snapshot)

Deprecated: `elastro index fix` (TTY only; prefer `health fix --yes` off TTY).

## 9. Cleanup

```bash
# leftover scratch from an aborted run (`index list` prints a table)
elastro -c "$CFG" index list "elastro-lima-manual-*"
elastro -c "$CFG" index list "elastro-scratch-lima-manual-*"
# if any names printed:
# elastro -c "$CFG" index delete NAME --yes

rm -f /tmp/elastro-lima-manual.yaml /tmp/elastro-lima-manual.painless
unset CFG INDEX PASS SCRIPT_ID SCRIPT_FILE POLICY TEMPLATE PATTERN STAMP
```

In the port-forward terminal: Ctrl-C.

Confirm nothing is still listening:

```bash
curl -sS -o /dev/null --max-time 2 http://127.0.0.1:9205; echo pf_down:$?
```

Expect a non-zero curl (connection refused).

## Do not run on shared Lima

- `coverage templates apply apm-traces --yes` without `--policy-name` / `--template-name` / `--index-pattern`
- `ilm start` / `ilm stop --yes`
- `cluster settings --enable-routing … --yes`
- `snapshot restore` / `snapshot delete` / `snapshot repo delete` on existing repos
- `health fix --yes` / `assess --fix --yes`
- `index delete` / `doc delete` / `datastream delete` on anything outside `elastro-lima-*` / `elastro-scratch-*`
- Inventing a Fleet API key (`ELASTRO_FLEET_API_KEY`) for a live Kibana test
