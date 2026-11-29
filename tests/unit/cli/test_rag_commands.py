"""CLI tests for rag command group registration."""

from click.testing import CliRunner

from elastro.cli.commands.rag import rag_group


def test_rag_group_exposes_ingest_and_update() -> None:
    assert "ingest" in rag_group.commands
    assert "update" in rag_group.commands


def test_rag_help_does_not_connect() -> None:
    result = CliRunner().invoke(rag_group, ["--help"])
    assert result.exit_code == 0
    assert "ingest" in result.output
    assert "update" in result.output
