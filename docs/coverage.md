# Coverage & Readiness

Elastro’s `coverage` group validates the Elasticsearch side of APM and Beats rollouts: opinionated ILM + index templates, post-instrumentation data arrival checks, APM/Beats health rules, and an optional read-only Fleet status helper.

It does **not** deploy agents, enroll Fleet policies, or SSH to hosts.

## CLI

Global `-o json|yaml|table` is on the root group.

```bash
# List shipped templates
elastro coverage templates list

# Preview ILM + template bodies (no cluster writes)
elastro coverage templates apply apm-traces --dry-run

# Apply (non-interactive)
elastro coverage templates apply metricbeat --policy-name custom-metrics --yes
# Shared-cluster scratch apply (does not overwrite traces-apm*)
elastro coverage templates apply apm-traces --yes \
  --policy-name elastro-scratch-apm --template-name elastro-scratch-apm \
  --index-pattern 'elastro-scratch-traces-*'

# Data arrival / freshness
elastro coverage check --service my-app --window 15m
elastro coverage check --pattern "traces-apm*" --min-docs 100 --max-age 5m
# --all is a full APM+Beats gate: every default pattern must pass
elastro -o table coverage check --all
# Skip patterns with no matching streams (Lima without metricbeat)
elastro coverage check --all --skip-absent

# Combined readiness report
elastro -o json coverage report

# Optional Fleet (yaml coverage.fleet or ELASTRO_FLEET_* env; never log the key)
elastro -o json coverage fleet status
elastro coverage fleet agents --policy apm-apps
```

Exit codes: `0` success (or all checks pass); `1` operational failure; `2` usage error or a failed coverage/readiness check. Declining an interactive apply confirm exits `0`.

`elastro health assess --feature apm` and `--feature beats` filter to those coverage rules **and keep cluster-wide FAIL findings** (for example `cluster.block.*`). They are **not** passed to Elasticsearch `_health_report`. `--feature disk` is forwarded to `_health_report` and does **not** include custom security / cluster-block / APM / Beats findings.

## Lima / local k3s access

The Lima `elastic-telemetry` Elasticsearch NodePort is not reachable from the Mac. Port-forward the service, and do **not** assume `~/.elastic/config.yaml` matches the Lima password:

```bash
kubectl --kubeconfig ~/.kube/config-lima-k3s -n elastic-telemetry \
  port-forward --address 127.0.0.1 svc/elasticsearch 9205:9200
```

Use a 0600 temp config (or the `elastic-credentials` / `elastic-password` kube secret). Laptop profile credentials will 401 against Lima.

## Python API

```python
from elastro import ElasticsearchClient
from elastro.coverage.templates import TemplateManager
from elastro.coverage.validators import CoverageValidator
from elastro.coverage.readiness import ReadinessReporter

client = ElasticsearchClient()
client.connect()

tm = TemplateManager(client)
tm.apply("apm-traces", dry_run=True)
tm.apply("filebeat-logs", ilm_policy_name="logs-30d")

v = CoverageValidator(client)
report = v.check_service("checkout-service", window="15m")
report = v.check_pattern("metrics-apm*", min_docs=50, max_age="10m")

ready = ReadinessReporter(client).report(window="15m")
```

Fleet is imported only when used:

```python
from elastro.coverage.fleet import FleetClient

fc = FleetClient(kibana_url, api_key)
agents = fc.list_agents(policy_id="...")
```

## Configuration

```yaml
coverage:
  default_window: 15m
  templates_path: null   # optional directory of extra YAML templates
  fleet:
    enabled: false
    kibana_url: null
    api_key: null        # never commit a key; use env
```

Set `coverage.fleet.enabled: true` before `elastro coverage fleet …`, or enable via env. The API key is never logged.

- Dedicated: `ELASTRO_FLEET_ENABLED`, `ELASTRO_FLEET_KIBANA_URL`, `ELASTRO_FLEET_API_KEY`
- Generic loader: `ELASTIC_COVERAGE_FLEET_ENABLED`, `ELASTIC_COVERAGE_FLEET_KIBANA_URL`, `ELASTIC_COVERAGE_FLEET_API_KEY`

JSON/YAML `coverage fleet status` when disabled prints `{enabled: false}` and exits 0.

`elastro coverage check --all` (and the default `elastro coverage report` coverage section) is a **full APM+Beats gate**: every default pattern must pass — APM `traces-apm*`, `metrics-apm*`, `logs-apm*`, classic Beats `filebeat-*` / `metricbeat-*`, and data-stream Beats `logs-filebeat*` / `metrics-metricbeat*`. `--skip-absent` skips patterns with no matching streams. Use `--pattern` or `--service` when you only instrumented one group.

Shipped templates: `apm-traces`, `apm-metrics`, `filebeat-logs` (alias `filebeat`, pattern `logs-filebeat*`), `metricbeat-metrics` (alias `metricbeat`, pattern `metrics-metricbeat*`). They use priority `100` (below typical Fleet/integration templates), omit replica counts, and do **not** match classic `filebeat-*` / `metricbeat-*` daily indices. `apply` is for clusters without Fleet-managed APM/Beats templates; do not apply on top of Elastic Agent integrations. Overrides: `--retention-days`, `--rollover-size`, `--hot-max-age`, `--warm-min-age`, `--policy-name`.

`elastro coverage report` is read-only: it does not write `elastro-health-audit`.
