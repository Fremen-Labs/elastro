"""CLI tests for --yes on remaining delete commands."""

from unittest.mock import MagicMock, patch

from click.testing import CliRunner

from elastro.cli.cli import cli
from elastro.cli.commands.datastream import delete_datastream
from elastro.cli.commands.ilm import ilm_group
from elastro.cli.commands.index import delete_index
from elastro.cli.commands.template import template_group


def _client() -> MagicMock:
    client = MagicMock()
    client.is_connected.return_value = True
    client.get_client.return_value = client.client
    return client


def test_index_delete_without_yes_exits_2() -> None:
    with patch("elastro.cli.commands.index.IndexManager") as cls:
        result = CliRunner().invoke(delete_index, ["logs"], obj=_client())
    assert result.exit_code == 2
    assert "--yes is required" in result.stderr
    cls.return_value.delete.assert_not_called()


def test_index_delete_yes_calls_manager() -> None:
    with patch("elastro.cli.commands.index.IndexManager") as cls:
        cls.return_value.delete.return_value = {"acknowledged": True}
        result = CliRunner().invoke(delete_index, ["logs", "--yes"], obj=_client())
    assert result.exit_code == 0, result.stderr
    cls.return_value.delete.assert_called_once_with("logs")


def test_index_delete_force_still_skips_confirm() -> None:
    with patch("elastro.cli.commands.index.IndexManager") as cls:
        cls.return_value.delete.return_value = {"acknowledged": True}
        result = CliRunner().invoke(delete_index, ["logs", "--force"], obj=_client())
    assert result.exit_code == 0, result.stderr
    cls.return_value.delete.assert_called_once_with("logs")


def test_datastream_delete_without_yes_exits_2() -> None:
    with patch("elastro.cli.commands.datastream.DatastreamManager") as cls:
        result = CliRunner().invoke(delete_datastream, ["logs-app"], obj=_client())
    assert result.exit_code == 2
    assert "--yes is required" in result.stderr
    cls.return_value.delete.assert_not_called()


def test_template_delete_without_yes_exits_2() -> None:
    with patch("elastro.cli.commands.template.TemplateManager") as cls:
        result = CliRunner().invoke(template_group, ["delete", "t"], obj=_client())
    assert result.exit_code == 2
    assert "--yes is required" in result.stderr
    cls.return_value.delete.assert_not_called()


def test_ilm_delete_without_yes_exits_2() -> None:
    with patch("elastro.cli.commands.ilm.IlmManager") as cls:
        result = CliRunner().invoke(ilm_group, ["delete", "policy"], obj=_client())
    assert result.exit_code == 2
    assert "--yes is required" in result.stderr
    cls.return_value.delete_policy.assert_not_called()


def test_utils_templates_delete_without_yes_exits_2() -> None:
    with patch("elastro.cli.commands.utils.TemplateManager") as cls:
        result = CliRunner().invoke(
            cli, ["utils", "templates", "delete", "t"], obj=_client()
        )
    assert result.exit_code == 2
    assert "--yes is required" in result.stderr
    cls.return_value.delete.assert_not_called()


def test_utils_aliases_delete_without_yes_exits_2() -> None:
    with patch("elastro.cli.commands.utils.AliasManager") as cls:
        result = CliRunner().invoke(
            cli, ["utils", "aliases", "delete", "a", "i"], obj=_client()
        )
    assert result.exit_code == 2
    assert "--yes is required" in result.stderr
    cls.return_value.delete.assert_not_called()


def test_doc_bulk_delete_without_yes_exits_2(tmp_path) -> None:
    ids = tmp_path / "ids.json"
    ids.write_text('["doc-1"]', encoding="utf-8")
    with patch("elastro.cli.commands.document.DocumentManager") as cls:
        result = CliRunner().invoke(
            cli,
            ["doc", "bulk-delete", "logs", "--file", str(ids)],
            obj=_client(),
        )
    assert result.exit_code == 2
    assert "--yes is required" in result.stderr
    cls.assert_not_called()


def test_doc_bulk_delete_invalid_json_exits_2(tmp_path) -> None:
    ids = tmp_path / "ids.txt"
    ids.write_text("probe-1\n", encoding="utf-8")
    with patch("elastro.cli.commands.document.DocumentManager") as cls:
        result = CliRunner().invoke(
            cli,
            ["doc", "bulk-delete", "logs", "--file", str(ids)],
            obj=_client(),
        )
    assert result.exit_code == 2, result.output + result.stderr
    assert "not valid JSON" in result.stderr
    cls.assert_not_called()


def test_doc_bulk_delete_non_list_json_exits_2(tmp_path) -> None:
    ids = tmp_path / "ids.json"
    ids.write_text('{"id": "doc-1"}', encoding="utf-8")
    with patch("elastro.cli.commands.document.DocumentManager") as cls:
        result = CliRunner().invoke(
            cli,
            ["doc", "bulk-delete", "logs", "--file", str(ids)],
            obj=_client(),
        )
    assert result.exit_code == 2, result.output + result.stderr
    assert "JSON array" in result.stderr
    cls.assert_not_called()


def test_utils_templates_delete_yes_calls_manager() -> None:
    with patch("elastro.cli.commands.utils.TemplateManager") as cls:
        cls.return_value.delete.return_value = {"acknowledged": True}
        result = CliRunner().invoke(
            cli, ["utils", "templates", "delete", "t", "--yes"], obj=_client()
        )
    assert result.exit_code == 0, result.stderr
    cls.return_value.delete.assert_called_once_with("t", template_type="index")
