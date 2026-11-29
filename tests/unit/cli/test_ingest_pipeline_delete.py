"""CLI tests for --yes on ingest pipeline delete."""

from unittest.mock import MagicMock

from click.testing import CliRunner

from elastro.cli.commands.ingest import ingest_group


def _client() -> MagicMock:
    client = MagicMock()
    client.is_connected.return_value = True
    client.get_client.return_value = client.client
    return client


def test_pipeline_delete_without_yes_exits_2() -> None:
    client = _client()
    result = CliRunner().invoke(
        ingest_group, ["pipeline", "delete", "web-logs"], obj=client
    )
    assert result.exit_code == 2
    assert "--yes is required" in result.stderr
    client.client.ingest.delete_pipeline.assert_not_called()


def test_pipeline_delete_yes_calls_es() -> None:
    client = _client()
    result = CliRunner().invoke(
        ingest_group, ["pipeline", "delete", "web-logs", "--yes"], obj=client
    )
    assert result.exit_code == 0, result.stderr
    client.client.ingest.delete_pipeline.assert_called_once_with(id="web-logs")
