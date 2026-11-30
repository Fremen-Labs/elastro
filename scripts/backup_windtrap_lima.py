#!/usr/bin/env python3
"""Backup Windtrap soak indices and the Kibana soak-tracking dashboard.

Writes mappings, settings, aliases, gzipped NDJSON docs, and Kibana saved
objects (dashboard + deep references). Does not store credentials.

Restore: see RESTORE.md in the backup directory.
"""

from __future__ import annotations

import argparse
import gzip
import json
import os
import stat
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator
from urllib.parse import quote

import urllib3
from elasticsearch import Elasticsearch
from elasticsearch.helpers import scan

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

WINDTRAP_INDICES = [
    "windtrap-soak-logs",
    "windtrap-soak-runs",
    "windtrap-soak-events",
    "windtrap-soak-findings",
    "windtrap-soak-checkins",
]
DASHBOARD_ID = "windtrap-soak-tracking"
SETTINGS_DROP = {
    "uuid",
    "provided_name",
    "creation_date",
    "creation_date_string",
    "version",
    "history",
    "resize",
    "routing",
}


def _http() -> urllib3.PoolManager:
    return urllib3.PoolManager(
        cert_reqs="CERT_NONE", timeout=urllib3.Timeout(connect=10, read=120)
    )


def _auth_header(user: str, password: str) -> str:
    import base64

    token = base64.b64encode(f"{user}:{password}".encode()).decode()
    return f"Basic {token}"


def kibana_request(
    http: urllib3.PoolManager,
    method: str,
    url: str,
    auth: str,
    body: bytes | None = None,
    content_type: str = "application/json",
) -> tuple[int, bytes]:
    headers = {
        "Authorization": auth,
        "kbn-xsrf": "true",
        "Content-Type": content_type,
    }
    resp = http.request(method, url, body=body, headers=headers, preload_content=True)
    return resp.status, resp.data


def as_dict(value: Any) -> Any:
    if value is None:
        return None
    if isinstance(value, (dict, list, str, int, float, bool)):
        return value
    body = getattr(value, "body", None)
    if body is not None:
        return body
    if hasattr(value, "items"):
        return dict(value)
    return value


def sanitize_settings(settings: dict[str, Any]) -> dict[str, Any]:
    index_settings = dict((settings.get("index") or settings))
    for key in list(index_settings):
        if key in SETTINGS_DROP or key.startswith("routing."):
            index_settings.pop(key, None)
    return {"index": index_settings}


def dump_index(es: Elasticsearch, out_dir: Path, name: str) -> dict[str, Any]:
    idx_dir = out_dir / "es" / "indices" / name
    idx_dir.mkdir(parents=True, exist_ok=True)
    mapping = as_dict(es.indices.get_mapping(index=name))
    settings = as_dict(es.indices.get_settings(index=name, flat_settings=False))
    aliases = as_dict(es.indices.get_alias(index=name))
    count = as_dict(es.count(index=name))
    (idx_dir / "mapping.json").write_text(
        json.dumps(mapping, indent=2), encoding="utf-8"
    )
    raw_settings = settings.get(name, {}).get("settings", {})
    (idx_dir / "settings.raw.json").write_text(
        json.dumps(settings, indent=2), encoding="utf-8"
    )
    (idx_dir / "settings.restore.json").write_text(
        json.dumps(sanitize_settings(raw_settings), indent=2), encoding="utf-8"
    )
    (idx_dir / "aliases.json").write_text(
        json.dumps(aliases, indent=2), encoding="utf-8"
    )
    (idx_dir / "count.json").write_text(json.dumps(count, indent=2), encoding="utf-8")

    docs_path = idx_dir / "docs.ndjson.gz"
    written = 0
    t0 = time.time()
    with gzip.open(docs_path, "wt", encoding="utf-8") as handle:
        for doc in scan(
            es,
            index=name,
            query={"query": {"match_all": {}}},
            size=1000,
            preserve_order=False,
            request_timeout=120,
        ):
            row = {
                "_id": doc.get("_id"),
                "_source": doc.get("_source") or {},
            }
            handle.write(json.dumps(row, separators=(",", ":")) + "\n")
            written += 1
            if written % 50000 == 0:
                print(f"  {name}: {written} docs…", flush=True)
    elapsed = time.time() - t0
    meta = {
        "index": name,
        "count_api": count.get("count"),
        "docs_written": written,
        "elapsed_sec": round(elapsed, 2),
        "docs_ndjson_gz": str(docs_path),
        "bytes_gz": docs_path.stat().st_size,
    }
    (idx_dir / "dump_meta.json").write_text(
        json.dumps(meta, indent=2), encoding="utf-8"
    )
    if written != count.get("count"):
        print(
            f"WARN {name}: count API {count.get('count')} vs dumped {written}",
            file=sys.stderr,
        )
    return meta


def export_dashboard(
    http: urllib3.PoolManager, kibana: str, auth: str, dest: Path
) -> None:
    dest.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(
        {
            "objects": [{"type": "dashboard", "id": DASHBOARD_ID}],
            "includeReferencesDeep": True,
        }
    ).encode()
    status, data = kibana_request(
        http, "POST", f"{kibana.rstrip('/')}/api/saved_objects/_export", auth, payload
    )
    if status >= 300:
        raise SystemExit(f"Kibana export failed HTTP {status}: {data[:500]!r}")
    (dest / "windtrap-soak-tracking.ndjson").write_bytes(data)

    find_url = (
        f"{kibana.rstrip('/')}/api/saved_objects/_find"
        f"?type=index-pattern&search={quote('windtrap')}&per_page=50"
    )
    status, data = kibana_request(http, "GET", find_url, auth)
    if status >= 300:
        raise SystemExit(f"Kibana data-view find failed HTTP {status}: {data[:500]!r}")
    (dest / "index-pattern-find.json").write_bytes(data)
    found = json.loads(data.decode())
    objects = [
        {"type": "index-pattern", "id": item["id"]}
        for item in found.get("saved_objects") or []
    ]
    if objects:
        payload = json.dumps(
            {"objects": objects, "includeReferencesDeep": False}
        ).encode()
        status, data = kibana_request(
            http,
            "POST",
            f"{kibana.rstrip('/')}/api/saved_objects/_export",
            auth,
            payload,
        )
        if status >= 300:
            raise SystemExit(
                f"Kibana data-view export failed HTTP {status}: {data[:500]!r}"
            )
        (dest / "windtrap-index-patterns.ndjson").write_bytes(data)

    dash_url = f"{kibana.rstrip('/')}/api/saved_objects/dashboard/{quote(DASHBOARD_ID)}"
    status, data = kibana_request(http, "GET", dash_url, auth)
    if status >= 300:
        raise SystemExit(f"Kibana dashboard get failed HTTP {status}: {data[:500]!r}")
    (dest / "dashboard-object.json").write_bytes(data)


def write_restore_md(out: Path) -> None:
    text = f"""# Restore Windtrap soak (Lima)

Backup directory: `{out}`

Dashboard: https://kibana.lan/app/dashboards#/view/{DASHBOARD_ID}

## Elasticsearch indices

For each index under `es/indices/<name>/`:

```bash
# recreate (example: windtrap-soak-logs)
curl -u elastic:"$PASS" -H 'Content-Type: application/json' \\
  -X PUT "http://127.0.0.1:9205/INDEX_NAME" \\
  --data-binary @es/indices/INDEX_NAME/settings.restore.json

curl -u elastic:"$PASS" -H 'Content-Type: application/json' \\
  -X PUT "http://127.0.0.1:9205/INDEX_NAME/_mapping" \\
  --data-binary @es/indices/INDEX_NAME/mapping.json   # unwrap the outer index key first
```

Bulk reload gzipped NDJSON with the Python restore helper:

```bash
python3.13 scripts/backup_windtrap_lima.py --restore --in {out} \\
  --es-url http://127.0.0.1:9205 --kibana-url http://127.0.0.1:5601
```

## Kibana dashboard

```bash
curl -u elastic:"$PASS" -H 'kbn-xsrf: true' \\
  -X POST "http://127.0.0.1:5601/api/saved_objects/_import?overwrite=true" \\
  --form file=@kibana/windtrap-soak-tracking.ndjson
```

Then open https://kibana.lan/app/dashboards#/view/{DASHBOARD_ID}
"""
    (out / "RESTORE.md").write_text(text, encoding="utf-8")


def restore(
    out: Path, es: Elasticsearch, kibana: str, auth: str, http: urllib3.PoolManager
) -> None:
    from elasticsearch.helpers import bulk

    for name in WINDTRAP_INDICES:
        idx_dir = out / "es" / "indices" / name
        mapping_blob = json.loads(
            (idx_dir / "mapping.json").read_text(encoding="utf-8")
        )
        mappings = mapping_blob[name]["mappings"]
        settings = json.loads(
            (idx_dir / "settings.restore.json").read_text(encoding="utf-8")
        )
        if es.indices.exists(index=name):
            print(f"restore: index {name} already exists, skipping create", flush=True)
        else:
            es.indices.create(index=name, mappings=mappings, settings=settings)
            print(f"restore: created {name}", flush=True)

        def _actions() -> Iterator[dict[str, Any]]:
            with gzip.open(
                idx_dir / "docs.ndjson.gz", "rt", encoding="utf-8"
            ) as handle:
                for line in handle:
                    row = json.loads(line)
                    yield {
                        "_op_type": "index",
                        "_index": name,
                        "_id": row.get("_id"),
                        "_source": row.get("_source") or {},
                    }

        ok, errors = bulk(es, _actions(), chunk_size=1000, request_timeout=120)
        err_n = errors if isinstance(errors, int) else len(errors or [])
        print(f"restore: bulk {name} ok={ok} errors={err_n}", flush=True)
        es.indices.refresh(index=name)

    ndjson = out / "kibana" / "windtrap-soak-tracking.ndjson"
    with ndjson.open("rb") as handle:
        body = handle.read()
    boundary = "----elastroBackup"
    disposition = (
        'Content-Disposition: form-data; name="file"; '
        'filename="windtrap-soak-tracking.ndjson"\r\n'
    )
    header = f"--{boundary}\r\n{disposition}Content-Type: application/ndjson\r\n\r\n"
    form = header.encode() + body + f"\r\n--{boundary}--\r\n".encode()
    status, data = kibana_request(
        http,
        "POST",
        f"{kibana.rstrip('/')}/api/saved_objects/_import?overwrite=true",
        auth,
        form,
        content_type=f"multipart/form-data; boundary={boundary}",
    )
    print(f"restore: kibana import HTTP {status} {data[:300]!r}", flush=True)
    if status >= 300:
        raise SystemExit("Kibana import failed")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--es-url", default=os.environ.get("ELASTIC_URL", "http://127.0.0.1:9205")
    )
    parser.add_argument(
        "--kibana-url", default=os.environ.get("KIBANA_URL", "http://127.0.0.1:5601")
    )
    parser.add_argument("--user", default=os.environ.get("ELASTIC_USERNAME", "elastic"))
    parser.add_argument("--password-env", default="ELASTIC_PASSWORD")
    parser.add_argument(
        "--out",
        default="",
        help="Backup dir (default: sibling elastro-backups/windtrap-soak-<stamp>)",
    )
    parser.add_argument("--restore", action="store_true")
    parser.add_argument("--in", dest="restore_in", default="")
    args = parser.parse_args()
    password = os.environ.get(args.password_env, "")
    if not password:
        raise SystemExit(
            f"Set {args.password_env} (do not pass the password on the CLI)"
        )

    es = Elasticsearch(
        args.es_url,
        basic_auth=(args.user, password),
        verify_certs=False,
        request_timeout=120,
    )
    http = _http()
    auth = _auth_header(args.user, password)

    if args.restore:
        src = Path(args.restore_in or args.out)
        if not src.is_dir():
            raise SystemExit("--restore requires --in / --out directory")
        restore(src, es, args.kibana_url, auth, http)
        return 0

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    if args.out:
        out = Path(args.out)
    else:
        # Sibling of the git repo: .../elastro/elastro-backups (not inside the tree).
        repo = Path(__file__).resolve().parents[1]
        root = repo.parent / "elastro-backups"
        out = root / f"windtrap-soak-{stamp}"
    out.mkdir(parents=True, exist_ok=True)
    os.chmod(out, stat.S_IRWXU)

    health = as_dict(es.cluster.health())
    cat = as_dict(
        es.cat.indices(
            index="windtrap-soak-*,gold-*",
            format="json",
            h="health,status,index,docs.count,store.size,pri,rep",
        )
    )
    (out / "es").mkdir(exist_ok=True)
    (out / "es" / "cluster-health.json").write_text(
        json.dumps(health, indent=2), encoding="utf-8"
    )
    (out / "es" / "cat-protected.json").write_text(
        json.dumps(cat, indent=2), encoding="utf-8"
    )
    (out / "es" / "snapshot-repos.json").write_text(
        json.dumps(
            as_dict(es.snapshot.get_repository(name="*")), indent=2, default=str
        ),
        encoding="utf-8",
    )

    print(f"backup dir: {out}", flush=True)
    print(f"cluster: {health.get('cluster_name')} {health.get('status')}", flush=True)
    export_dashboard(http, args.kibana_url, auth, out / "kibana")
    print("kibana dashboard exported", flush=True)

    metas = []
    for name in WINDTRAP_INDICES:
        print(f"dumping {name}…", flush=True)
        metas.append(dump_index(es, out, name))

    manifest = {
        "stamp": stamp,
        "es_url": args.es_url,
        "kibana_url": args.kibana_url,
        "dashboard_id": DASHBOARD_ID,
        "dashboard_url": f"https://kibana.lan/app/dashboards#/view/{DASHBOARD_ID}?_g=(filters:!())",
        "indices": metas,
        "cluster_name": health.get("cluster_name"),
        "cluster_status": health.get("status"),
        "active_shards": health.get("active_shards"),
    }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    write_restore_md(out)
    print(
        json.dumps(
            {
                "ok": True,
                "out": str(out),
                "docs": {m["index"]: m["docs_written"] for m in metas},
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
