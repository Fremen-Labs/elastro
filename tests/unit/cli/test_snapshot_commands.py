"""CLI tests for snapshot restore wizard failure exits."""

from unittest.mock import MagicMock, patch

from click.testing import CliRunner

from elastro.cli.commands.snapshot import snapshot_group
from elastro.core.errors import OperationError


def _client() -> MagicMock:
    client = MagicMock()
    client.is_connected.return_value = True
    client.get_client.return_value = client.client
    return client


def test_restore_wizard_repo_list_failure_exits_1() -> None:
    client = _client()
    manager = MagicMock()
    manager.list_repositories.side_effect = OperationError("repo list failed")
    with patch("elastro.cli.commands.snapshot.SnapshotManager", return_value=manager):
        result = CliRunner().invoke(snapshot_group, ["restore"], obj=client)

    assert result.exit_code == 1
    assert "repo list failed" in result.stderr
    manager.list_snapshots.assert_not_called()


def test_restore_wizard_snapshot_list_failure_exits_1() -> None:
    client = _client()
    manager = MagicMock()
    manager.list_repositories.return_value = {"backup": {"type": "fs"}}
    manager.list_snapshots.side_effect = OperationError("snap list failed")
    with patch("elastro.cli.commands.snapshot.SnapshotManager", return_value=manager):
        result = CliRunner().invoke(snapshot_group, ["restore", "backup"], obj=client)

    assert result.exit_code == 1
    assert "snap list failed" in result.stderr
