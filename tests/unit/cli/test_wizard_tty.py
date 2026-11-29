"""CLI tests: remaining interactive wizards require a TTY."""

from unittest.mock import MagicMock, patch

import pytest
from click.testing import CliRunner

from elastro.cli.cli import cli
from elastro.cli.commands.ilm import ilm_group
from elastro.core.client import ElasticsearchClient


def _client() -> MagicMock:
    client = MagicMock()
    client.is_connected.return_value = True
    client.get_client.return_value = client.client
    return client


def test_index_wizard_non_tty_exits_2(monkeypatch) -> None:
    connect = MagicMock()
    monkeypatch.setattr(ElasticsearchClient, "connect", connect)
    result = CliRunner().invoke(cli, ["index", "wizard"])
    assert result.exit_code == 2
    assert "interactive wizard requires a TTY" in result.stderr
    connect.assert_not_called()


def test_template_wizard_non_tty_exits_2(monkeypatch) -> None:
    connect = MagicMock()
    monkeypatch.setattr(ElasticsearchClient, "connect", connect)
    result = CliRunner().invoke(cli, ["template", "wizard"])
    assert result.exit_code == 2
    assert "interactive wizard requires a TTY" in result.stderr
    connect.assert_not_called()


def test_ilm_create_wizard_non_tty_exits_2(monkeypatch) -> None:
    connect = MagicMock()
    monkeypatch.setattr(ElasticsearchClient, "connect", connect)
    result = CliRunner().invoke(cli, ["ilm", "create", "policy"])
    assert result.exit_code == 2
    assert "interactive wizard requires a TTY" in result.stderr
    connect.assert_not_called()


def test_ilm_create_from_file_skips_tty_gate(tmp_path) -> None:
    policy = tmp_path / "policy.json"
    policy.write_text('{"policy": {"phases": {}}}')
    with patch("elastro.cli.commands.ilm.IlmManager") as cls:
        cls.return_value.create_policy.return_value = True
        result = CliRunner().invoke(
            ilm_group, ["create", "policy", "--file", str(policy)], obj=_client()
        )
    assert result.exit_code == 0, result.stderr
    cls.return_value.create_policy.assert_called_once()


def test_config_init_non_tty_exits_2() -> None:
    result = CliRunner().invoke(cli, ["config", "init"])
    assert result.exit_code == 2
    assert "interactive wizard requires a TTY" in result.stderr


def test_ingest_pipeline_wizard_non_tty_exits_2() -> None:
    result = CliRunner().invoke(cli, ["ingest", "pipeline", "wizard"])
    assert result.exit_code == 2
    assert "interactive wizard requires a TTY" in result.stderr


def test_index_fix_non_tty_exits_2(monkeypatch) -> None:
    connect = MagicMock()
    monkeypatch.setattr(ElasticsearchClient, "connect", connect)
    result = CliRunner().invoke(cli, ["index", "fix"])
    assert result.exit_code == 2
    assert "interactive wizard requires a TTY" in result.stderr
    connect.assert_not_called()


@pytest.mark.parametrize(
    "args",
    [
        ["config", "init", "--help"],
        ["index", "wizard", "--help"],
        ["index", "fix", "--help"],
        ["template", "wizard", "--help"],
        ["ilm", "create", "--help"],
        ["ingest", "pipeline", "wizard", "--help"],
        ["ml", "init-job", "--help"],
        ["painless", "scaffold", "--help"],
        ["snapshot", "restore", "--help"],
    ],
)
def test_wizard_help_mentions_tty(args: list[str]) -> None:
    result = CliRunner().invoke(cli, args)
    assert result.exit_code == 0, result.output
    assert "TTY" in result.output
