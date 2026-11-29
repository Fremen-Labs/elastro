"""
Datastream management commands for the CLI.
"""

import json
from typing import Any, Dict, Optional

import rich_click as click

from elastro.cli.completion import complete_datastreams
from elastro.cli.context import require_client
from elastro.cli.errors import confirm_or_exit
from elastro.core.client import ElasticsearchClient
from elastro.core.datastream import DatastreamManager
from elastro.core.errors import OperationError
from elastro.core.logger import get_logger

logger = get_logger(__name__)


@click.command("create", no_args_is_help=True)
@click.argument("name", type=str)
@click.option(
    "--settings",
    type=click.Path(exists=True, readable=True),
    help="Path to settings file",
)
@click.pass_obj
def create_datastream(
    client: ElasticsearchClient, name: str, settings: Optional[str]
) -> None:
    """
    Create a datastream.

    Initializes a new data stream. Requires a matching index template to be created first.

    Examples:

    Create a new datastream (requires matching template):
    ```bash
    elastro datastream create logs-my-app-prod
    ```
    """
    require_client()
    logger.info("datastream.create name=%s", name)
    datastream_manager = DatastreamManager(client)

    # Load settings if provided
    if settings:
        with open(settings, "r") as f:
            settings_data = json.load(f)
    else:
        settings_data = {}

    try:
        result = datastream_manager.create(name, settings_data)
        click.echo(json.dumps(result, indent=2))
        click.echo(f"Datastream '{name}' created successfully.")
    except OperationError as e:
        click.echo(f"Error creating datastream: {str(e)}", err=True)
        exit(1)


@click.command("list")
@click.pass_obj
def list_datastreams(client: ElasticsearchClient) -> None:
    """
    List all datastreams.

    Retrieves all data streams in the cluster.

    Examples:

    List all datastreams:
    ```bash
    elastro datastream list
    ```
    """
    require_client()
    logger.info("datastream.list")
    datastream_manager = DatastreamManager(client)

    try:
        result = datastream_manager.list()
        click.echo(json.dumps(result, indent=2))
    except OperationError as e:
        click.echo(f"Error listing datastreams: {str(e)}", err=True)
        exit(1)


@click.command("get", no_args_is_help=True)
@click.argument("name", type=str, shell_complete=complete_datastreams)
@click.pass_obj
def get_datastream(client: ElasticsearchClient, name: str) -> None:
    """
    Get information about a datastream.

    Retrieves detailed metadata for a specific data stream including generation and indices.

    Examples:

    Get details for datastreams matching pattern:
    ```bash
    elastro datastream get logs-*
    ```
    """
    require_client()
    logger.info("datastream.get name=%s", name)
    datastream_manager = DatastreamManager(client)

    try:
        result = datastream_manager.get(name)
        click.echo(json.dumps(result, indent=2))
    except OperationError as e:
        click.echo(f"Error retrieving datastream: {str(e)}", err=True)
        exit(1)


@click.command("delete", no_args_is_help=True)
@click.argument("name", type=str, shell_complete=complete_datastreams)
@click.option("--force", is_flag=True, help="Force deletion without confirmation")
@click.option("--yes", is_flag=True, help="Skip confirmation (required off TTY)")
@click.option(
    "--dry-run",
    is_flag=True,
    help="Preview deletion without executing (scriptable with -o json)",
)
@click.pass_obj
def delete_datastream(
    client: ElasticsearchClient,
    name: str,
    force: bool,
    yes: bool,
    dry_run: bool,
) -> None:
    """
    Delete a datastream.

    Permanently removes a data stream and its backing indices.

    Examples:

    Delete a datastream and its backing indices:
    ```bash
    elastro datastream delete logs-my-app-debug --yes
    elastro -o json datastream delete logs-my-app-debug --dry-run
    ```
    """
    require_client()
    logger.info(
        "datastream.delete name=%s force=%s yes=%s dry_run=%s",
        name,
        force,
        yes,
        dry_run,
    )
    from elastro.cli.deletion import emit_delete_preview, preview_datastream_delete

    if dry_run:
        emit_delete_preview(preview_datastream_delete(client, name))
        return

    confirm_or_exit(
        f"Are you sure you want to delete datastream '{name}'?", yes=yes or force
    )
    datastream_manager = DatastreamManager(client)

    try:
        result = datastream_manager.delete(name)
        click.echo(json.dumps(result, indent=2))
        click.echo(f"Datastream '{name}' deleted successfully.")
    except OperationError as e:
        click.echo(f"Error deleting datastream: {str(e)}", err=True)
        exit(1)


@click.command("rollover", no_args_is_help=True)
@click.argument("name", type=str, shell_complete=complete_datastreams)
@click.option("--max-age", type=str, help="Maximum age (e.g., '7d')")
@click.option("--max-docs", type=int, help="Maximum number of documents")
@click.option("--max-size", type=str, help="Maximum size (e.g., '5gb')")
@click.pass_obj
def rollover_datastream(
    client: ElasticsearchClient,
    name: str,
    max_age: Optional[str],
    max_docs: Optional[int],
    max_size: Optional[str],
) -> None:
    """
    Rollover a datastream.

    Manually rolls over a data stream, creating a new backing index.
    You can optionally provide conditions to only rollover if met.

    Examples:

    Unconditional rollover (force new index):
    ```bash
    elastro datastream rollover logs-my-app-prod
    ```

    Conditional rollover (only if condition met):
    ```bash
    elastro datastream rollover logs-my-app-prod --max-size 50gb
    ```
    """
    require_client()
    logger.info(
        "datastream.rollover name=%s max_age=%s max_docs=%s max_size=%s",
        name,
        max_age or "-",
        max_docs if max_docs is not None else "-",
        max_size or "-",
    )
    datastream_manager = DatastreamManager(client)

    # Prepare conditions
    conditions: Dict[str, Any] = {}
    if max_age:
        conditions["max_age"] = max_age
    if max_docs:
        conditions["max_docs"] = max_docs
    if max_size:
        conditions["max_size"] = max_size

    try:
        result = datastream_manager.rollover(name, conditions)
        click.echo(json.dumps(result, indent=2))
        if result.get("rolled_over", False):
            click.echo(f"Datastream '{name}' rolled over successfully.")
        else:
            click.echo(f"Datastream '{name}' was not rolled over. Conditions not met.")
    except OperationError as e:
        click.echo(f"Error rolling over datastream: {str(e)}", err=True)
        exit(1)
