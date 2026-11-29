"""CLI tests for snapshot restore wizard and direct restore flags."""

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
    with patch("elastro.cli.commands.snapshot.stdin_is_tty", return_value=True):
        with patch(
            "elastro.cli.commands.snapshot.SnapshotManager", return_value=manager
        ):
            result = CliRunner().invoke(snapshot_group, ["restore"], obj=client)

    assert result.exit_code == 1
    assert "repo list failed" in result.stderr
    manager.list_snapshots.assert_not_called()


def test_restore_wizard_snapshot_list_failure_exits_1() -> None:
    client = _client()
    manager = MagicMock()
    manager.list_repositories.return_value = {"backup": {"type": "fs"}}
    manager.list_snapshots.side_effect = OperationError("snap list failed")
    with patch("elastro.cli.commands.snapshot.stdin_is_tty", return_value=True):
        with patch(
            "elastro.cli.commands.snapshot.SnapshotManager", return_value=manager
        ):
            result = CliRunner().invoke(
                snapshot_group, ["restore", "backup"], obj=client
            )

    assert result.exit_code == 1
    assert "snap list failed" in result.stderr


def test_restore_without_args_off_tty_exits_2() -> None:
    result = CliRunner().invoke(snapshot_group, ["restore"], obj=_client())
    assert result.exit_code == 2
    assert "repository and snapshot are required" in result.stderr


def test_restore_direct_without_yes_exits_2() -> None:
    manager = MagicMock()
    with patch("elastro.cli.commands.snapshot.SnapshotManager", return_value=manager):
        result = CliRunner().invoke(
            snapshot_group, ["restore", "backup", "snap_1"], obj=_client()
        )
    assert result.exit_code == 2
    assert "--yes is required" in result.stderr
    manager.restore_snapshot.assert_not_called()


def test_restore_direct_yes_passes_indices() -> None:
    manager = MagicMock()
    manager.restore_snapshot.return_value = {"accepted": True}
    with patch("elastro.cli.commands.snapshot.SnapshotManager", return_value=manager):
        result = CliRunner().invoke(
            snapshot_group,
            ["restore", "backup", "snap_1", "--indices", "logs-*", "--yes"],
            obj=_client(),
        )
    assert result.exit_code == 0, result.stderr
    manager.restore_snapshot.assert_called_once_with(
        "backup",
        "snap_1",
        indices="logs-*",
        rename_pattern=None,
        rename_replacement=None,
        wait_for_completion=False,
    )


def test_repo_delete_without_yes_exits_2() -> None:
    manager = MagicMock()
    with patch("elastro.cli.commands.snapshot.SnapshotManager", return_value=manager):
        result = CliRunner().invoke(
            snapshot_group, ["repo", "delete", "backup"], obj=_client()
        )
    assert result.exit_code == 2
    assert "--yes is required" in result.stderr
    manager.delete_repository.assert_not_called()


def test_repo_delete_yes_calls_manager() -> None:
    manager = MagicMock()
    manager.delete_repository.return_value = True
    with patch("elastro.cli.commands.snapshot.SnapshotManager", return_value=manager):
        result = CliRunner().invoke(
            snapshot_group, ["repo", "delete", "backup", "--yes"], obj=_client()
        )
    assert result.exit_code == 0, result.stderr
    manager.delete_repository.assert_called_once_with("backup")


def test_snapshot_delete_without_yes_exits_2() -> None:
    manager = MagicMock()
    with patch("elastro.cli.commands.snapshot.SnapshotManager", return_value=manager):
        result = CliRunner().invoke(
            snapshot_group, ["delete", "backup", "snap_1"], obj=_client()
        )
    assert result.exit_code == 2
    assert "--yes is required" in result.stderr
    manager.delete_snapshot.assert_not_called()


def test_snapshot_delete_yes_calls_manager() -> None:
    manager = MagicMock()
    manager.delete_snapshot.return_value = True
    with patch("elastro.cli.commands.snapshot.SnapshotManager", return_value=manager):
        result = CliRunner().invoke(
            snapshot_group,
            ["delete", "backup", "snap_1", "--yes"],
            obj=_client(),
        )
    assert result.exit_code == 0, result.stderr
    manager.delete_snapshot.assert_called_once_with("backup", "snap_1")
