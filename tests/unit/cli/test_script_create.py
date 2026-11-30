"""CLI tests: script create requires --file off TTY."""

from unittest.mock import MagicMock, patch

from click.testing import CliRunner

from elastro.cli.cli import cli
from elastro.core.client import ElasticsearchClient


def test_script_create_requires_file_off_tty(monkeypatch) -> None:
    connect = MagicMock()
    monkeypatch.setattr(ElasticsearchClient, "connect", connect)
    result = CliRunner().invoke(cli, ["script", "create", "visits-inc"])
    assert result.exit_code == 2
    assert "--file is required in non-interactive mode" in result.stderr
    connect.assert_not_called()


def test_script_create_interactive_requires_tty(monkeypatch) -> None:
    connect = MagicMock()
    monkeypatch.setattr(ElasticsearchClient, "connect", connect)
    result = CliRunner().invoke(
        cli, ["script", "create", "visits-inc", "--interactive"]
    )
    assert result.exit_code == 2
    assert "interactive editor requires a TTY" in result.stderr
    connect.assert_not_called()


def test_script_create_from_file_off_tty(tmp_path, monkeypatch) -> None:
    source = tmp_path / "visits.painless"
    source.write_text("ctx._source.visits += 1\n")
    connect = MagicMock()
    monkeypatch.setattr(ElasticsearchClient, "connect", connect)
    with patch("elastro.cli.commands.script.ScriptManager") as cls:
        cls.return_value.put_script.return_value = {"acknowledged": True}
        result = CliRunner().invoke(
            cli,
            [
                "-h",
                "http://localhost:9205",
                "script",
                "create",
                "visits-inc",
                "--file",
                str(source),
            ],
        )
    assert result.exit_code == 0, result.stderr
    cls.return_value.put_script.assert_called_once()
