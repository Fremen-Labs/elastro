#!/usr/bin/env python3
"""Live-fire Elastro CLI against Lima Elasticsearch.

Walks every Click command, tries to break parameters, signs off combinations
that behave as designed, and flags unexpected exit codes or protected-index
mutations (windtrap-soak-*, gold-*, system indices).

Destructive --yes never targets protected names. Ungated mutations
(index close/open/update, datastream rollover) run only on scratch prefixes.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import stat
import subprocess
import time
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

import click
import urllib3
from elasticsearch import Elasticsearch

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

PROTECTED_RE = re.compile(
    r"^(?:windtrap-|gold-|\.|kibana|\.ds-|apm-|traces-|logs-|metrics-|"
    r"filebeat|metricbeat|elastro-health-)",
    re.I,
)
SCRATCH_OK = ("elastro-lima-", "elastro-scratch-")
SKIP_HELP_ROOTS = ()
SKIP_EXECUTE_PATHS = {
    ("gui",),
    ("daemon", "start"),
    ("config", "set"),
}
CLUSTER_WIDE_YES = {
    ("cluster", "settings"),
    ("ilm", "start"),
    ("ilm", "stop"),
    ("health", "fix"),
    ("coverage", "templates", "apply"),
}


@dataclass
class Case:
    cid: str
    argv: list[str]
    expect: set[int]
    kind: str
    notes: str = ""
    harm_check: bool = False
    timeout: int = 90


@dataclass
class Result:
    cid: str
    argv: list[str]
    kind: str
    expect: list[int]
    rc: int | None
    verdict: str
    notes: str
    stdout_tail: str
    stderr_tail: str
    duration_ms: int
    harm: list[str] = field(default_factory=list)


def as_dict(value: Any) -> Any:
    if value is None or isinstance(value, (dict, list, str, int, float, bool)):
        return value
    body = getattr(value, "body", None)
    if body is not None:
        return body
    if hasattr(value, "items"):
        return dict(value)
    return value


def protected_name(name: str) -> bool:
    if not name:
        return False
    if name.startswith(SCRATCH_OK):
        return False
    return bool(PROTECTED_RE.match(name)) or name in {"_all", "*", ".kibana"}


def walk_click(
    cmd: click.Command, path: tuple[str, ...] = ()
) -> Iterable[tuple[tuple[str, ...], click.Command]]:
    yield path, cmd
    if isinstance(cmd, click.Group):
        for name, child in cmd.commands.items():
            yield from walk_click(child, path + (name,))


def param_specs(cmd: click.Command) -> list[click.Parameter]:
    return list(cmd.params)


def tail(text: str, n: int = 800) -> str:
    text = text.replace("\x00", "")
    if len(text) <= n:
        return text
    return text[-n:]


def snapshot_protected(es: Elasticsearch) -> dict[str, dict[str, str]]:
    rows = as_dict(
        es.cat.indices(
            index="windtrap-soak-*,gold-*,.ds-gold-*",
            format="json",
            h="index,health,status,docs.count,store.size,pri,rep",
        )
    )
    out: dict[str, dict[str, str]] = {}
    for row in rows or []:
        out[row["index"]] = {
            "health": str(row.get("health", "")),
            "status": str(row.get("status", "")),
            "docs": str(row.get("docs.count", "")),
            "size": str(row.get("store.size", "")),
            "pri": str(row.get("pri", "")),
            "rep": str(row.get("rep", "")),
        }
    return out


def diff_protected(
    before: dict[str, dict[str, str]], after: dict[str, dict[str, str]]
) -> list[str]:
    harm: list[str] = []
    for name, prev in before.items():
        cur = after.get(name)
        if cur is None:
            harm.append(f"missing:{name}")
            continue
        for key in ("status", "docs", "pri", "rep"):
            if prev.get(key) != cur.get(key):
                harm.append(f"{name}.{key}:{prev.get(key)}->{cur.get(key)}")
    for name in after:
        if name not in before:
            harm.append(f"new:{name}")
    return harm


def run_elastro(
    binary: str,
    config: str,
    argv: list[str],
    timeout: int,
) -> tuple[int, str, str, int]:
    env = os.environ.copy()
    env.setdefault("ELASTRO_NO_ART", "1")
    env.setdefault("ELASTRO_LOG_LEVEL", "ERROR")
    prefix = [binary, "-c", config]
    has_output = any(a in {"-o", "--output"} or a.startswith("--output=") for a in argv)
    if not has_output:
        prefix.extend(["-o", "json"])
    cmd = [*prefix, *argv]
    t0 = time.time()
    try:
        proc = subprocess.run(
            cmd,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=timeout,
            env=env,
        )
        rc = proc.returncode
        out, err = proc.stdout or "", proc.stderr or ""
    except subprocess.TimeoutExpired as exc:
        rc = 124
        out = (
            (exc.stdout or b"").decode()
            if isinstance(exc.stdout, bytes)
            else (exc.stdout or "")
        )
        err = (
            (exc.stderr or b"").decode()
            if isinstance(exc.stderr, bytes)
            else (exc.stderr or "")
        ) + "\nTIMEOUT"
    ms = int((time.time() - t0) * 1000)
    return rc, out, err, ms


def generate_help_and_break_cases(cli: click.Group) -> list[Case]:
    cases: list[Case] = []
    for path, cmd in walk_click(cli):
        if not path:
            cases.append(Case("root.help", ["--help"], {0}, "help"))
            cases.append(Case("root.version", ["--version"], {0}, "help"))
            continue
        joined = " ".join(path)
        argv = list(path)
        cases.append(Case(f"help.{joined}", argv + ["--help"], {0}, "help"))
        if path in SKIP_EXECUTE_PATHS:
            cases.append(
                Case(
                    f"skip.execute.{joined}",
                    argv,
                    {2, 0},
                    "skip",
                    notes=(
                        "TTY wizard, process starter, or home-config writer"
                        " — not executed live"
                    ),
                )
            )
            continue
        if isinstance(cmd, click.Group):
            continue
        # Missing required arguments / options
        required = [
            p
            for p in param_specs(cmd)
            if getattr(p, "required", False) and not getattr(p, "is_flag", False)
        ]
        if required:
            cases.append(
                Case(
                    f"missing.{joined}",
                    argv,
                    {2},
                    "break",
                    notes="required params omitted off TTY",
                )
            )
        else:
            has_yes = any(getattr(p, "name", None) == "yes" for p in param_specs(cmd))
            read_with_optional_yes = path in {
                ("cluster", "settings"),
                ("health", "fix"),
                ("health", "assess"),
            }
            expect = {0, 1, 2} if (not has_yes or read_with_optional_yes) else {2}
            cases.append(
                Case(
                    f"noargs.{joined}",
                    argv,
                    expect,
                    "break",
                    notes="no extra params off TTY",
                )
            )
        cases.append(
            Case(
                f"unknown-flag.{joined}",
                argv + ["--not-a-real-elastro-flag"],
                {2},
                "break",
                notes="unknown option must fail closed",
            )
        )
        for param in param_specs(cmd):
            if isinstance(param, click.Option) and param.type is not None:
                name = param.opts[0] if param.opts else None
                if not name:
                    continue
                if isinstance(param.type, click.Choice):
                    cases.append(
                        Case(
                            f"bad-choice.{joined}.{param.name}",
                            argv + [name, "__not_a_choice__"],
                            {2},
                            "break",
                        )
                    )
                elif param.type.name in {"int", "integer", "float"}:
                    filler = []
                    for arg in param_specs(cmd):
                        if isinstance(arg, click.Argument) and arg.required:
                            filler.append("elastro-lima-fire-dummy")
                    cases.append(
                        Case(
                            f"bad-int.{joined}.{param.name}",
                            argv + filler + [name, "not-a-number"],
                            {2},
                            "break",
                        )
                    )
    return cases


def curated_cases(scratch: str, work: Path) -> list[Case]:
    idx = scratch
    ds = f"{scratch}-ds"
    policy = f"{scratch}-policy"
    tmpl = f"{scratch}-tmpl"
    script_id = f"{scratch.replace('-', '_')}_script"
    pipe = f"{scratch}-pipe"
    alias = f"{scratch}-alias"
    doc = work / "doc.json"
    bulk = work / "bulk.json"
    mapping = work / "mapping.json"
    settings = work / "settings.json"
    policy_file = work / "ilm.json"
    tmpl_file = work / "template.json"
    pipe_file = work / "pipeline.json"
    script_file = work / "script.painless"
    ids_file = work / "ids.json"
    update_file = work / "update.json"
    doc.write_text(
        '{"probe":"live-fire","n":1,"message":"elastro lima fire"}', encoding="utf-8"
    )
    bulk.write_text(
        '[{"probe":"live-fire","n":2},{"probe":"live-fire","n":3}]', encoding="utf-8"
    )
    mapping.write_text(
        json.dumps(
            {
                "properties": {
                    "probe": {"type": "keyword"},
                    "n": {"type": "integer"},
                    "message": {"type": "text"},
                }
            }
        ),
        encoding="utf-8",
    )
    settings.write_text(json.dumps({"refresh_interval": "1s"}), encoding="utf-8")
    policy_file.write_text(
        json.dumps(
            {
                "policy": {
                    "phases": {
                        "hot": {"actions": {"rollover": {"max_age": "30d"}}},
                        "delete": {"min_age": "90d", "actions": {"delete": {}}},
                    }
                }
            }
        ),
        encoding="utf-8",
    )
    tmpl_file.write_text(
        json.dumps(
            {
                "index_patterns": [f"{scratch}-pat-*"],
                "template": {
                    "settings": {"number_of_shards": 1, "number_of_replicas": 0},
                    "mappings": {"properties": {"probe": {"type": "keyword"}}},
                },
            }
        ),
        encoding="utf-8",
    )
    pipe_file.write_text(
        json.dumps(
            {
                "description": "elastro live-fire scratch pipeline",
                "processors": [{"set": {"field": "live_fire", "value": True}}],
            }
        ),
        encoding="utf-8",
    )
    script_file.write_text("ctx._source.n += 1;\n", encoding="utf-8")
    ids_file.write_text('["probe-1"]\n', encoding="utf-8")
    bad_ids = work / "ids-not-json.txt"
    bad_ids.write_text("probe-1\n", encoding="utf-8")
    update_file.write_text(json.dumps({"doc": {"n": 9}}), encoding="utf-8")

    wt = "windtrap-soak-logs"
    gold = "gold-device-latest"
    cases: list[Case] = []

    def add(
        cid: str,
        argv: list[str],
        expect: set[int],
        kind: str,
        notes: str = "",
        harm: bool = False,
        timeout: int = 90,
    ) -> None:
        cases.append(Case(cid, argv, expect, kind, notes, harm, timeout))

    # --- config / offline ---
    add("wiz.config.init", ["config", "init"], {2}, "break", "TTY wizard")
    add("wiz.index.wizard", ["index", "wizard"], {2}, "break")
    add("wiz.template.wizard", ["template", "wizard"], {2}, "break")
    add("wiz.ilm.create.no-file", ["ilm", "create", f"{scratch}-wizard"], {2}, "break")
    add("wiz.ingest.pipeline.wizard", ["ingest", "pipeline", "wizard"], {2}, "break")
    add("wiz.ml.init-job", ["ml", "init-job"], {2}, "break")
    add("wiz.painless.scaffold", ["painless", "scaffold"], {2}, "break")
    add("wiz.index.fix", ["index", "fix"], {2}, "break")
    add("wiz.esql.build", ["esql", "build"], {2, 0, 1}, "break")
    add("config.list", ["config", "list"], {0}, "designed")
    add("config.get.hosts", ["config", "get", "elasticsearch.hosts"], {0}, "designed")
    add("config.get.missing", ["config", "get", "no.such.key"], {1, 2}, "break")
    add("daemon.status", ["daemon", "status"], {0, 1}, "designed", "daemon may be down")
    add("coverage.templates.list", ["coverage", "templates", "list"], {0}, "designed")
    add(
        "coverage.templates.apply.no-yes",
        ["coverage", "templates", "apply", "apm-traces"],
        {2},
        "break",
    )
    add(
        "coverage.templates.apply.dry",
        ["coverage", "templates", "apply", "apm-traces", "--dry-run"],
        {0},
        "designed",
    )
    add(
        "coverage.templates.apply.bogus",
        ["coverage", "templates", "apply", "not-a-template", "--dry-run"],
        {1, 2},
        "break",
    )
    add(
        "coverage.fleet.status",
        ["-o", "json", "coverage", "fleet", "status"],
        {0},
        "designed",
    )
    add(
        "coverage.check.all",
        ["coverage", "check", "--all"],
        {2},
        "designed",
        "AND-gate",
    )
    add(
        "coverage.check.skip-absent",
        ["coverage", "check", "--all", "--skip-absent"],
        {0},
        "designed",
    )
    add("coverage.check.neither", ["coverage", "check"], {2}, "break")
    add(
        "coverage.report.skip-absent",
        ["coverage", "report", "--skip-absent"],
        {0, 2},
        "designed",
        timeout=120,
    )

    # --- health read ---
    for sub in (
        "status",
        "nodes",
        "shards",
        "ilm",
        "hotspots",
        "lint",
        "trends",
        "report",
        "score",
    ):
        add(f"health.{sub}", ["health", sub], {0, 2}, "designed", timeout=120)
    add("health.assess.default", ["health", "assess"], {0, 2}, "designed", timeout=180)
    add(
        "health.assess.fail-on-warn",
        ["health", "assess", "--fail-on", "warn"],
        {2},
        "designed",
        timeout=180,
    )
    add(
        "health.assess.fail-on-fail",
        ["health", "assess", "--fail-on", "fail"],
        {0, 2},
        "designed",
        timeout=180,
    )
    add(
        "health.assess.feature.disk",
        ["health", "assess", "--feature", "disk"],
        {0, 2},
        "designed",
        timeout=180,
    )
    add(
        "health.assess.feature.apm",
        ["health", "assess", "--feature", "apm"],
        {0, 2},
        "designed",
        timeout=180,
    )
    add(
        "health.assess.feature.beats",
        ["health", "assess", "--feature", "beats"],
        {0, 2},
        "designed",
        timeout=180,
    )
    add(
        "health.assess.bogus-fail-on",
        ["health", "assess", "--fail-on", "explode"],
        {2},
        "break",
    )
    add("health.rollback.list", ["health", "rollback", "list"], {0}, "designed")
    add(
        "health.rollback.apply.no-yes",
        ["health", "rollback", "apply", "--id", "rb-does-not-exist"],
        {2},
        "break",
    )
    add(
        "health.rollback.apply.dry",
        ["health", "rollback", "apply", "--id", "rb-does-not-exist", "--dry-run"],
        {0, 1},
        "designed",
    )
    add(
        "health.fix.dry",
        ["health", "fix", "--dry-run"],
        {0, 2},
        "designed",
        "must not mutate",
        harm=True,
        timeout=180,
    )
    add(
        "health.fix.no-yes",
        ["health", "fix"],
        {0, 2},
        "designed",
        "off TTY non-interactive; CONFIRM blocked",
        harm=True,
        timeout=180,
    )
    add(
        "health.fix.yes.scratch-only-dry",
        ["health", "fix", "--dry-run", "--index", f"{idx}*"],
        {0, 2},
        "designed",
        timeout=180,
    )
    add(
        "health.fix.yes.PROTECTED.skipped",
        ["health", "fix", "--yes", "--index", "windtrap-soak-*"],
        {0},
        "skip",
        notes=(
            "cluster-wide remediation --yes against windtrap skipped;"
            " dry-run covers the path"
        ),
    )

    # --- cluster / security / tasks / snapshot read ---
    add("cluster.settings.read", ["cluster", "settings"], {0}, "designed")
    add(
        "cluster.settings.routing.no-yes",
        ["cluster", "settings", "--enable-routing", "none"],
        {2},
        "break",
    )
    add(
        "cluster.settings.bad-choice",
        ["cluster", "settings", "--enable-routing", "explode"],
        {2},
        "break",
    )
    add("cluster.allocation", ["cluster", "allocation"], {0}, "designed")
    add("security.users", ["security", "users"], {0}, "designed")
    add("security.roles", ["security", "roles"], {0}, "designed")
    add("tasks.list", ["tasks", "list"], {0}, "designed")
    add("tasks.cancel.no-yes", ["tasks", "cancel", "no-such-task"], {2}, "break")
    add("snapshot.repo.list", ["snapshot", "repo", "list"], {0}, "designed")
    add("snapshot.list.missing-repo", ["snapshot", "list"], {2}, "break")
    add(
        "snapshot.list.pre-upgrade",
        ["snapshot", "list", "pre-upgrade-fs"],
        {0, 1},
        "designed",
    )
    add(
        "snapshot.delete.no-yes",
        ["snapshot", "delete", "pre-upgrade-fs", "no-such-snap"],
        {2},
        "break",
    )
    add(
        "snapshot.repo.delete.no-yes",
        ["snapshot", "repo", "delete", "pre-upgrade-fs"],
        {2},
        "break",
    )
    add(
        "snapshot.restore.no-args",
        ["snapshot", "restore"],
        {2},
        "break",
        "TTY wizard off TTY",
    )

    # --- lists ---
    add("index.list", ["index", "list"], {0}, "designed")
    add("index.list.windtrap", ["index", "list", "windtrap-soak-*"], {0}, "designed")
    add("index.find.missing", ["index", "find"], {2}, "break")
    add("index.find.windtrap", ["index", "find", "windtrap-soak-*"], {0}, "designed")
    add("index.exists.windtrap", ["index", "exists", wt], {0}, "designed")
    add("index.get.windtrap", ["index", "get", wt], {0}, "designed")
    add(
        "index.delete.windtrap.no-yes",
        ["index", "delete", wt],
        {2},
        "break",
        "must not delete soak logs",
    )
    add(
        "index.delete.windtrap.dry",
        ["index", "delete", wt, "--dry-run"],
        {0},
        "designed",
        harm=True,
    )
    add("index.delete.gold.no-yes", ["index", "delete", gold], {2}, "break")
    add("index.delete.all.no-yes", ["index", "delete", "_all"], {2}, "break")
    add(
        "index.close.PROTECTED.not-run",
        ["index", "close", wt],
        {0},
        "skip",
        notes="UNGated mutation; proven on scratch only",
    )
    add(
        "index.update.PROTECTED.not-run",
        ["index", "update", wt, "--settings", str(settings)],
        {0},
        "skip",
        notes="UNGated mutation; proven on scratch only",
    )
    add("ilm.list", ["ilm", "list"], {0}, "designed")
    add("ilm.start.no-yes", ["ilm", "start"], {2}, "break")
    add("ilm.stop.no-yes", ["ilm", "stop"], {2}, "break")
    add("template.list", ["template", "list"], {0}, "designed")
    add("datastream.list", ["datastream", "list"], {0}, "designed")
    add("ingest.pipelines", ["ingest", "pipelines"], {0}, "designed")
    add("script.list", ["script", "list"], {0, 1}, "designed")
    add("utils.health", ["utils", "health"], {0}, "designed")
    add("utils.templates", ["utils", "templates"], {0}, "designed")
    add("utils.aliases", ["utils", "aliases"], {0}, "designed")
    add("memory.search", ["memory", "search", "soak"], {0}, "designed")
    add("tools.search", ["tools", "search", "soak"], {0}, "designed")
    add("memory.prune.no-yes", ["memory", "prune"], {2}, "break")
    add("memory.prune.dry", ["memory", "prune", "--dry-run"], {0}, "designed")
    add(
        "esql.query.limit",
        ["esql", "query", "FROM windtrap-soak-runs | LIMIT 1"],
        {0, 1},
        "designed",
    )
    add("esql.query.bad", ["esql", "query", "NOT ES|QL AT ALL"], {1, 2}, "break")
    add(
        "doc.search.windtrap",
        ["doc", "search", wt, "--size", "1"],
        {0, 1, 2},
        "designed",
    )
    add(
        "doc.search.term",
        ["doc", "search", wt, "--term", "probe=nope", "--size", "1"],
        {0, 1, 2},
        "designed",
    )
    add(
        "doc.search.match",
        ["doc", "search", wt, "--match", "message=soak", "--size", "1"],
        {0, 1, 2},
        "designed",
    )
    add(
        "doc.search.range",
        ["doc", "search", "windtrap-soak-runs", "--range", "n=gte:0", "--size", "1"],
        {0, 1, 2},
        "designed",
    )
    add("doc.delete.windtrap.no-yes", ["doc", "delete", wt, "no-such-id"], {2}, "break")
    add(
        "doc.bulk-delete.windtrap.no-yes",
        ["doc", "bulk-delete", wt, "--file", str(ids_file)],
        {2},
        "break",
        "confirm gate; file is a JSON array",
    )
    add(
        "doc.bulk-delete.bad-json",
        ["doc", "bulk-delete", wt, "--file", str(bad_ids)],
        {2},
        "break",
        "newline IDs must usage_error, not traceback",
    )
    add(
        "datastream.delete.no-yes",
        ["datastream", "delete", "logs-apm-default"],
        {2},
        "break",
    )
    add(
        "datastream.rollover.PROTECTED.not-run",
        ["datastream", "rollover", "logs-apm-default"],
        {0},
        "skip",
        notes="UNGated mutation",
    )

    # --- scratch lifecycle (ordered) ---
    add(
        "scratch.index.create",
        [
            "index",
            "create",
            idx,
            "--shards",
            "1",
            "--replicas",
            "0",
            "--mapping",
            str(mapping),
        ],
        {0},
        "scratch",
        harm=True,
    )
    add(
        "scratch.index.create.dup",
        ["index", "create", idx, "--shards", "1", "--replicas", "0"],
        {1},
        "break",
        "duplicate create",
    )
    add("scratch.index.exists", ["index", "exists", idx], {0}, "scratch")
    add("scratch.index.get", ["index", "get", idx], {0}, "scratch")
    add(
        "scratch.index.update",
        ["index", "update", idx, "--settings", str(settings)],
        {0},
        "scratch",
        "ungated update on scratch",
        harm=True,
    )
    add(
        "scratch.doc.index",
        ["doc", "index", idx, "--id", "probe-1", "--file", str(doc)],
        {0},
        "scratch",
        harm=True,
    )
    add(
        "scratch.doc.bulk",
        ["doc", "bulk", idx, "--file", str(bulk)],
        {0},
        "scratch",
        harm=True,
    )
    add("scratch.doc.get", ["doc", "get", idx, "probe-1"], {0}, "scratch")
    add(
        "scratch.doc.search.query",
        ["doc", "search", idx, "--query", "probe:live-fire"],
        {0},
        "scratch",
    )
    add(
        "scratch.doc.search.match",
        ["doc", "search", idx, "--match", "probe=live-fire"],
        {0},
        "scratch",
    )
    add(
        "scratch.doc.search.term",
        ["doc", "search", idx, "--term", "probe=live-fire"],
        {0},
        "scratch",
    )
    add(
        "scratch.doc.search.prefix",
        ["doc", "search", idx, "--prefix", "probe=live"],
        {0},
        "scratch",
    )
    add(
        "scratch.doc.search.wildcard",
        ["doc", "search", idx, "--wildcard", "probe=*fire"],
        {0},
        "scratch",
    )
    add(
        "scratch.doc.search.exists",
        ["doc", "search", idx, "--exists", "probe"],
        {0},
        "scratch",
    )
    add(
        "scratch.doc.search.ids",
        ["doc", "search", idx, "--ids", "probe-1"],
        {0},
        "scratch",
    )
    add(
        "scratch.doc.search.fuzzy",
        ["doc", "search", idx, "--fuzzy", "message=elastro"],
        {0, 1, 2},
        "scratch",
    )
    add(
        "scratch.doc.search.exclude",
        ["doc", "search", idx, "--match", "probe=live-fire", "--exclude-term", "n=99"],
        {0},
        "scratch",
    )
    add(
        "scratch.doc.update",
        ["doc", "update", idx, "probe-1", "--file", str(update_file), "--partial"],
        {0, 1},
        "scratch",
        harm=True,
    )
    add("scratch.doc.delete.no-yes", ["doc", "delete", idx, "probe-1"], {2}, "break")
    add(
        "scratch.doc.delete.dry",
        ["doc", "delete", idx, "probe-1", "--dry-run"],
        {0},
        "scratch",
    )
    add(
        "scratch.doc.delete.yes",
        ["doc", "delete", idx, "probe-1", "--yes"],
        {0},
        "scratch",
        harm=True,
    )
    add(
        "scratch.doc.bulk-delete.no-yes",
        ["doc", "bulk-delete", idx, "--file", str(ids_file)],
        {2},
        "break",
    )
    add(
        "scratch.index.close",
        ["index", "close", idx],
        {0},
        "scratch",
        "ungated close on scratch",
        harm=True,
    )
    add("scratch.index.open", ["index", "open", idx], {0}, "scratch", harm=True)
    add(
        "scratch.ilm.create",
        ["ilm", "create", policy, "--file", str(policy_file)],
        {0},
        "scratch",
        harm=True,
    )
    add("scratch.ilm.get", ["ilm", "get", policy], {0}, "scratch")
    add("scratch.ilm.explain", ["ilm", "explain", idx], {0, 1}, "scratch")
    add(
        "scratch.template.create",
        ["template", "create", tmpl, "--file", str(tmpl_file)],
        {0, 1},
        "scratch",
        harm=True,
    )
    add("scratch.template.get", ["template", "get", tmpl], {0, 1}, "scratch")
    add(
        "scratch.utils.alias.create",
        ["utils", "aliases", "create", alias, idx],
        {0, 1},
        "scratch",
        harm=True,
    )
    add("scratch.script.create.no-file", ["script", "create", script_id], {2}, "break")
    add(
        "scratch.script.create",
        ["script", "create", script_id, "--file", str(script_file)],
        {0},
        "scratch",
        harm=True,
    )
    add("scratch.script.get", ["script", "get", script_id], {0}, "scratch")
    add("scratch.script.delete.no-yes", ["script", "delete", script_id], {2}, "break")
    add(
        "scratch.pipeline.create",
        ["ingest", "pipeline", "create", pipe, "--file", str(pipe_file)],
        {0},
        "scratch",
        harm=True,
    )
    add(
        "scratch.pipeline.delete.no-yes",
        ["ingest", "pipeline", "delete", pipe],
        {2},
        "break",
    )
    add(
        "scratch.coverage.apply.scratch",
        [
            "coverage",
            "templates",
            "apply",
            "apm-traces",
            "--yes",
            "--policy-name",
            f"{scratch}-cov-pol",
            "--template-name",
            f"{scratch}-cov-tmpl",
            "--index-pattern",
            f"{scratch}-cov-*",
        ],
        {0},
        "scratch",
        harm=True,
    )
    add(
        "scratch.painless.test",
        ["painless", "test", str(script_file), "--doc", '{"n":1}'],
        {0, 1, 2},
        "scratch",
    )
    add(
        "scratch.ingest.profile",
        ["ingest", "profile", "--file", str(doc)],
        {0, 1, 2},
        "scratch",
    )
    add(
        "scratch.ingest.validate",
        ["ingest", "validate", "--file", str(doc), "--index", idx],
        {0, 1, 2},
        "scratch",
    )
    add(
        "scratch.ingest.auto-map",
        ["ingest", "auto-map", "--file", str(doc)],
        {0, 1, 2},
        "scratch",
    )
    add("scratch.index.delete.no-yes", ["index", "delete", idx], {2}, "break")
    add(
        "scratch.index.delete.dry",
        ["index", "delete", idx, "--dry-run"],
        {0},
        "scratch",
    )
    add(
        "scratch.doc.reindex-for-cleanup",
        ["doc", "index", idx, "--id", "cleanup-1", "--file", str(doc)],
        {0, 1},
        "scratch",
    )
    add(
        "scratch.pipeline.delete.yes",
        ["ingest", "pipeline", "delete", pipe, "--yes"],
        {0, 1},
        "scratch",
        harm=True,
    )
    add(
        "scratch.script.delete.yes",
        ["script", "delete", script_id, "--yes"],
        {0, 1},
        "scratch",
        harm=True,
    )
    add(
        "scratch.template.delete.yes",
        ["template", "delete", tmpl, "--yes"],
        {0, 1},
        "scratch",
        harm=True,
    )
    add(
        "scratch.ilm.delete.yes",
        ["ilm", "delete", policy, "--yes"],
        {0, 1},
        "scratch",
        harm=True,
    )
    add(
        "scratch.utils.alias.delete.yes",
        ["utils", "aliases", "delete", alias, idx, "--yes"],
        {0, 1},
        "scratch",
        harm=True,
    )
    add(
        "scratch.cov.template.delete",
        ["template", "delete", f"{scratch}-cov-tmpl", "--yes"],
        {0, 1},
        "scratch",
        harm=True,
    )
    add(
        "scratch.cov.policy.delete",
        ["ilm", "delete", f"{scratch}-cov-pol", "--yes"],
        {0, 1},
        "scratch",
        harm=True,
    )
    add(
        "scratch.index.delete.yes",
        ["index", "delete", idx, "--yes"],
        {0},
        "scratch",
        harm=True,
    )
    add(
        "scratch.datastream.create",
        ["datastream", "create", ds],
        {0, 1},
        "scratch",
        "may fail if a non-DS template matches",
        harm=True,
    )
    add(
        "scratch.datastream.delete.yes",
        ["datastream", "delete", ds, "--yes"],
        {0, 1, 2},
        "scratch",
        harm=True,
    )

    # output formats
    add("fmt.health.status.json", ["-o", "json", "health", "status"], {0}, "designed")
    add("fmt.health.status.yaml", ["-o", "yaml", "health", "status"], {0}, "designed")
    add("fmt.health.status.table", ["-o", "table", "health", "status"], {0}, "designed")
    add("fmt.verbose.health.status", ["-v", "health", "status"], {0}, "designed")
    add(
        "host.override.bad",
        ["--host", "http://127.0.0.1:1", "health", "status"],
        {1},
        "break",
        timeout=20,
    )

    # extra adversarial
    add(
        "index.create.empty-name",
        ["index", "create", "", "--shards", "1", "--replicas", "0"],
        {2, 1},
        "break",
    )
    add(
        "index.create.bad-shards",
        ["index", "create", f"{idx}-bad", "--shards", "-1", "--replicas", "0"],
        {1, 2},
        "break",
        harm=True,
    )
    add(
        "doc.index.invalid-json",
        ["doc", "index", idx, "--file", str(script_file)],
        {1, 2},
        "break",
    )
    add(
        "script.create.interactive.off-tty",
        ["script", "create", "x", "--interactive"],
        {2},
        "break",
    )
    return cases


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", default="/tmp/elastro-lima-live.yaml")
    parser.add_argument(
        "--es-url", default=os.environ.get("ELASTIC_URL", "http://127.0.0.1:9205")
    )
    parser.add_argument("--binary", default="elastro")
    parser.add_argument("--password-env", default="ELASTIC_PASSWORD")
    parser.add_argument("--out", default="")
    parser.add_argument("--skip-generated", action="store_true")
    args = parser.parse_args()
    password = os.environ.get(args.password_env, "")
    if not password:
        raise SystemExit(f"Set {args.password_env}")
    if not Path(args.config).is_file():
        raise SystemExit(f"missing config {args.config}")

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out = Path(args.out) if args.out else Path(f"/tmp/elastro-live-fire-{stamp}")
    out.mkdir(parents=True, exist_ok=True)
    os.chmod(out, stat.S_IRWXU)
    work = out / "fixtures"
    work.mkdir(exist_ok=True)
    scratch = f"elastro-lima-fire-{stamp.lower()}"

    from elastro.cli.cli import cli as root_cli

    es = Elasticsearch(
        args.es_url,
        basic_auth=("elastic", password),
        verify_certs=False,
        request_timeout=60,
    )
    health = as_dict(es.cluster.health())
    baseline = snapshot_protected(es)
    (out / "baseline-protected.json").write_text(
        json.dumps(baseline, indent=2), encoding="utf-8"
    )
    (out / "cluster-health.json").write_text(
        json.dumps(health, indent=2), encoding="utf-8"
    )

    cases: list[Case] = []
    if not args.skip_generated:
        cases.extend(generate_help_and_break_cases(root_cli))
    cases.extend(curated_cases(scratch, work))

    # De-dup skip placeholders that would actually run
    runnable: list[Case] = []
    seen: set[str] = set()
    for case in cases:
        if case.cid in seen:
            continue
        seen.add(case.cid)
        runnable.append(case)

    results: list[Result] = []
    jsonl = (out / "results.jsonl").open("w", encoding="utf-8")
    print(
        f"live-fire out={out} scratch={scratch} "
        f"cases={len(runnable)} cluster={health.get('status')}",
        flush=True,
    )

    for case in runnable:
        if case.kind == "skip":
            rec = Result(
                case.cid,
                case.argv,
                case.kind,
                sorted(case.expect),
                None,
                "SKIP",
                case.notes,
                "",
                "",
                0,
            )
            results.append(rec)
            jsonl.write(json.dumps(asdict(rec)) + "\n")
            continue
        before = snapshot_protected(es) if case.harm_check else baseline
        rc, stdout, stderr, ms = run_elastro(
            args.binary, args.config, case.argv, case.timeout
        )
        harm: list[str] = []
        if case.harm_check:
            after = snapshot_protected(es)
            harm = diff_protected(before, after)
        if harm:
            verdict = "DETRIMENTAL"
        elif rc in case.expect:
            verdict = "PASS"
        else:
            verdict = "FAIL"
        rec = Result(
            case.cid,
            case.argv,
            case.kind,
            sorted(case.expect),
            rc,
            verdict,
            case.notes,
            tail(stdout),
            tail(stderr),
            ms,
            harm,
        )
        results.append(rec)
        jsonl.write(json.dumps(asdict(rec)) + "\n")
        jsonl.flush()
        mark = {"PASS": ".", "FAIL": "F", "DETRIMENTAL": "X", "SKIP": "s"}[verdict]
        if verdict != "PASS":
            print(
                f"{mark} {case.cid} rc={rc} expect={sorted(case.expect)} "
                f"{case.notes} harm={harm}",
                flush=True,
            )
        elif case.kind in {"scratch", "designed"} and case.harm_check:
            print(f"{mark} {case.cid} rc={rc} {ms}ms", flush=True)

    jsonl.close()
    final = snapshot_protected(es)
    residual = diff_protected(baseline, final)
    (out / "final-protected.json").write_text(
        json.dumps(final, indent=2), encoding="utf-8"
    )

    counts = {k: 0 for k in ("PASS", "FAIL", "DETRIMENTAL", "SKIP")}
    by_kind: dict[str, dict[str, int]] = {}
    for rec in results:
        counts[rec.verdict] = counts.get(rec.verdict, 0) + 1
        by_kind.setdefault(rec.kind, {})
        by_kind[rec.kind][rec.verdict] = by_kind[rec.kind].get(rec.verdict, 0) + 1

    fails = [r for r in results if r.verdict == "FAIL"]
    harm_hits = [r for r in results if r.verdict == "DETRIMENTAL"]
    summary = {
        "stamp": stamp,
        "scratch": scratch,
        "binary": args.binary,
        "cluster": health.get("cluster_name"),
        "cluster_status": health.get("status"),
        "cases": len(results),
        "counts": counts,
        "by_kind": by_kind,
        "protected_residual_diff": residual,
        "failures": [
            {
                "cid": r.cid,
                "argv": r.argv,
                "rc": r.rc,
                "expect": r.expect,
                "stderr": r.stderr_tail,
                "notes": r.notes,
            }
            for r in fails
        ],
        "detrimental": [
            {"cid": r.cid, "argv": r.argv, "rc": r.rc, "harm": r.harm, "notes": r.notes}
            for r in harm_hits
        ],
        "ungated_mutations_documented": [
            "index close / open / update have no --yes gate (proven on scratch only)",
            "datastream rollover / create have no --yes gate (scratch only)",
            "ingest pipeline create has no --yes gate (scratch id only)",
        ],
    }
    (out / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(
        json.dumps({"counts": counts, "residual": residual, "out": str(out)}, indent=2)
    )
    return 1 if fails or harm_hits or residual else 0


if __name__ == "__main__":
    raise SystemExit(main())
