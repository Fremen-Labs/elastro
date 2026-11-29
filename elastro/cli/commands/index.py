"""
Index management commands for the CLI.
"""

import json
from typing import Any

import rich_click as click

from elastro.cli.completion import complete_indices
from elastro.cli.context import require_client
from elastro.cli.errors import confirm_or_exit, stdin_is_tty, usage_error
from elastro.core.client import ElasticsearchClient
from elastro.core.errors import OperationError
from elastro.core.index import IndexManager
from elastro.core.logger import get_logger

logger = get_logger(__name__)


@click.command("create", no_args_is_help=True)
@click.argument("name", type=str)
@click.option(
    "--shards", type=int, default=1, help="Number of shards", show_default=True
)
@click.option(
    "--replicas", type=int, default=1, help="Number of replicas", show_default=True
)
@click.option(
    "--mapping",
    type=click.File("r"),
    help="Path to mapping file",
)
@click.option(
    "--settings",
    type=click.File("r"),
    help="Path to settings file",
)
@click.pass_obj
def create_index(
    client: ElasticsearchClient,
    name: str,
    shards: int,
    replicas: int,
    mapping: Any,
    settings: Any,
) -> None:
    """
    Create an index with the specified configuration.

    Create a new Elasticsearch index with explicit settings for shards and replicas.
    You can also provide a JSON file for mappings or full settings.

    Examples:

    Create a simple index with custom shards and replicas:
    ```bash
    elastro index create my-logs --shards 3 --replicas 2
    ```

    Create using a mapping file:
    ```bash
    elastro index create users --mapping ./user_mapping.json
    ```

    Create using full settings:
    ```bash
    elastro index create products --settings ./index_settings.json
    ```
    """
    require_client()
    logger.info("index.create name=%s shards=%s replicas=%s", name, shards, replicas)
    index_manager = IndexManager(client)

    # Prepare settings dictionary
    index_settings = {
        "settings": {"number_of_shards": shards, "number_of_replicas": replicas},
        "mappings": {},
    }

    # Load mappings from file if provided
    if mapping:
        mapping_data = json.load(mapping)
        index_settings["mappings"] = mapping_data

    # Load settings from file if provided (overriding defaults)
    if settings:
        settings_data = json.load(settings)
        index_settings["settings"].update(settings_data)

    try:
        result = index_manager.create(name, index_settings)
        click.echo(json.dumps(result, indent=2))
        click.echo(f"Index '{name}' created successfully.")
    except OperationError as e:
        click.echo(f"Error creating index: {str(e)}", err=True)
        exit(1)


@click.command("get")
@click.argument("name", type=str, shell_complete=complete_indices)
@click.pass_obj
def get_index(client: ElasticsearchClient, name: str) -> None:
    """
    Get information about an index.

    Retrieves the full settings, mappings, and metadata for a specific index.

    Examples:

    Get details for a specific index:
    ```bash
    elastro index get my-logs
    ```
    """
    require_client()
    logger.info("index.get name=%s", name)
    index_manager = IndexManager(client)

    try:
        result = index_manager.get(name)
        click.echo(json.dumps(result, indent=2))
    except OperationError as e:
        click.echo(f"Error retrieving index: {str(e)}", err=True)
        exit(1)


@click.command("exists")
@click.argument("name", type=str, shell_complete=complete_indices)
@click.pass_obj
def index_exists(client: ElasticsearchClient, name: str) -> None:
    """
    Check if an index exists.

    Returns a simple JSON boolean indicating presence.

    Examples:

    Check if an index exists:
    ```bash
    elastro index exists my-logs
    ```
    """
    require_client()
    logger.info("index.exists name=%s", name)
    index_manager = IndexManager(client)

    try:
        exists = index_manager.exists(name)
        click.echo(json.dumps({"exists": exists}, indent=2))
    except OperationError as e:
        click.echo(f"Error checking index: {str(e)}", err=True)
        exit(1)


@click.command("update", no_args_is_help=True)
@click.argument("name", type=str, shell_complete=complete_indices)
@click.option(
    "--settings",
    type=click.File("r"),
    required=True,
    help="Path to settings file",
)
@click.pass_obj
def update_index(client: ElasticsearchClient, name: str, settings: Any) -> None:
    """
    Update index settings.

    Dynamically updates the settings of an existing index.
    Note: Some settings (like analysis) require closing the index first.

    Examples:

    Update index settings from a file:
    ```bash
    elastro index update my-logs --settings ./new_settings.json
    ```
    """
    require_client()
    logger.info("index.update name=%s", name)
    index_manager = IndexManager(client)

    # Load settings from file
    settings_data = json.load(settings)

    try:
        result = index_manager.update(name, settings_data)
        click.echo(json.dumps(result, indent=2))
        click.echo(f"Index '{name}' updated successfully.")
    except OperationError as e:
        click.echo(f"Error updating index: {str(e)}", err=True)
        exit(1)


@click.command("delete", no_args_is_help=True)
@click.argument("name", type=str, shell_complete=complete_indices)
@click.option("--force", is_flag=True, help="Force deletion without confirmation")
@click.option("--yes", is_flag=True, help="Skip confirmation (required off TTY)")
@click.option(
    "--dry-run",
    is_flag=True,
    help="Preview deletion without executing (scriptable with -o json)",
)
@click.pass_obj
def delete_index(
    client: ElasticsearchClient, name: str, force: bool, yes: bool, dry_run: bool
) -> None:
    """
    Delete an index.

    Permanently removes an index and all its data.
    Requires confirmation unless --force is used.

    Examples:

    Delete an index (prompts for confirmation):
    ```bash
    elastro index delete my-logs
    ```

    Preview deletion:
    ```bash
    elastro -o json index delete my-logs --dry-run
    ```

    Delete without confirmation (required off TTY):
    ```bash
    elastro index delete my-logs --yes
    ```
    """
    require_client()
    logger.info(
        "index.delete name=%s force=%s yes=%s dry_run=%s", name, force, yes, dry_run
    )
    from elastro.cli.deletion import emit_delete_preview, preview_index_delete

    if dry_run:
        emit_delete_preview(preview_index_delete(client, name))
        return

    confirm_or_exit(
        f"Are you sure you want to delete index '{name}'?", yes=yes or force
    )
    index_manager = IndexManager(client)

    try:
        result = index_manager.delete(name)
        click.echo(json.dumps(result, indent=2))
        click.echo(f"Index '{name}' deleted successfully.")
    except OperationError as e:
        click.echo(f"Error deleting index: {str(e)}", err=True)
        exit(1)


@click.command("open")
@click.argument("name", type=str, shell_complete=complete_indices)
@click.pass_obj
def open_index(client: ElasticsearchClient, name: str) -> None:
    """
    Open an index.

    Opens a closed index, making it available for search and indexing again.

    Examples:

    Open a closed index:
    ```bash
    elastro index open my-logs
    ```
    """
    require_client()
    logger.info("index.open name=%s", name)
    index_manager = IndexManager(client)

    try:
        result = index_manager.open(name)
        click.echo(json.dumps(result, indent=2))
        click.echo(f"Index '{name}' opened successfully.")
    except OperationError as e:
        click.echo(f"Error opening index: {str(e)}", err=True)
        exit(1)


@click.command("close")
@click.argument("name", type=str, shell_complete=complete_indices)
@click.pass_obj
def close_index(client: ElasticsearchClient, name: str) -> None:
    """
    Close an index.

    Closes an index to perform maintenance or save resources.
    Closed indices consume disk space but no memory.

    Examples:

    Close an index to save resources:
    ```bash
    elastro index close my-logs
    ```
    """
    require_client()
    logger.info("index.close name=%s", name)
    index_manager = IndexManager(client)

    try:
        result = index_manager.close(name)
        click.echo(json.dumps(result, indent=2))
        click.echo(f"Index '{name}' closed successfully.")
    except OperationError as e:
        click.echo(f"Error closing index: {str(e)}", err=True)
        exit(1)


@click.command("list")
@click.argument("pattern", type=str, default="*", required=False)
@click.pass_obj
def list_indices(client: ElasticsearchClient, pattern: str) -> None:
    """
    List indices.

    Optionally provide a PATTERN to filter matching indices.
    Displays a formatted table of index statuses.

    Examples:

    List all indices:
    ```bash
    elastro index list
    ```

    List indices matching a pattern:
    ```bash
    elastro index list "logs-*"
    ```
    """
    require_client()
    logger.info("index.list pattern=%s", pattern)
    from rich import box
    from rich.console import Console
    from rich.table import Table

    index_manager = IndexManager(client)
    console = Console()

    try:
        indices = index_manager.list(pattern=pattern)

        if not indices:
            console.print(f"[yellow]No indices found matching pattern '{pattern}'[/]")
            return

        table = Table(title=f"Indices ({len(indices)})", box=box.ROUNDED)
        table.add_column("Health", justify="center")
        table.add_column("Status", justify="center")
        table.add_column("Name", style="bold cyan")
        table.add_column("Docs", justify="right")
        table.add_column("Size", justify="right")
        table.add_column("Pri/Rep", justify="center")

        for idx in indices:
            health = idx.get("health", "unknown")
            color = (
                "green"
                if health == "green"
                else "yellow"
                if health == "yellow"
                else "red"
            )

            table.add_row(
                f"[{color}]{health}[/]",
                idx.get("status", ""),
                idx.get("index", ""),
                idx.get("docs.count", "0"),
                idx.get("store.size", "0b"),
                f"{idx.get('pri', '0')}/{idx.get('rep', '0')}",
            )

        console.print(table)

    except OperationError as e:
        click.echo(f"Error listing indices: {str(e)}", err=True)
        exit(1)


@click.command("find", no_args_is_help=True)
@click.argument("pattern", type=str)
@click.pass_obj
def find_indices(client: ElasticsearchClient, pattern: str) -> None:
    """
    Find indices matching a pattern.

    Wrapper for 'list' that requires a pattern argument.

    Examples:

    Find indices starting with 'users-':
    ```bash
    elastro index find "users-*"
    ```

    Find all Kibana system indices:
    ```bash
    elastro index find "*.kibana"
    ```
    """
    require_client()
    logger.info("index.find pattern=%s", pattern)
    # Simply delegate to the list implementation
    # We invoke it manually passing the context object 'client' and the pattern
    # But since Click commands are wrapped, it's easier to just call the logic directly or duplicating minimal logic.
    # Duplicating minimal logic for clarity and specific 'Find' header if we wanted,
    # but re-using the exact same function body is DRY.
    # Let's just call the same logic.
    ctx = click.get_current_context(silent=True)
    if ctx:
        ctx.invoke(list_indices, pattern=pattern)


@click.command("wizard", no_args_is_help=False)
@click.pass_obj
def index_wizard(client: ElasticsearchClient) -> None:
    """
    Interactive TTY index creation wizard.

    Guides you through creating an index using "Certified Engineer" best practices.
    Select from a list of optimized recipes for common use cases. Off TTY it exits 2.

    Examples:

    Launch the wizard (TTY):
    ```bash
    elastro index wizard
    ```
    """
    if not stdin_is_tty():
        usage_error("interactive wizard requires a TTY")
    require_client()
    logger.info("index.wizard")
    from rich.console import Console
    from rich.panel import Panel
    from rich.prompt import Confirm, IntPrompt, Prompt
    from rich.syntax import Syntax

    from .index_recipes import RECIPES

    console = Console()
    index_manager = IndexManager(client)

    console.print(
        Panel.fit(
            "[bold cyan]Elastro Index Wizard[/]\n"
            "Select a recipe to generate an optimized index configuration.",
            border_style="cyan",
        )
    )

    # 1. Display Recipes
    for key, recipe in RECIPES.items():
        console.print(f"[bold green]{key}[/]. [bold white]{recipe.name}[/]")
        console.print(f"   [dim]{recipe.description}[/]\n")

    # 2. Select Recipe
    choice = Prompt.ask(
        "Select a recipe number", choices=list(RECIPES.keys()), default="1"
    )
    recipe = RECIPES[choice]

    console.print(f"\n[bold]Selected:[/]: [cyan]{recipe.name}[/]")
    console.print(f"[italic]{recipe.description}[/]\n")

    # 3. Prompt for Basic Info
    console.print("\n[bold]1. Basic Information:[/bold]")
    console.print(
        "Indices define where your documents live. Using descriptive, lowercase names (e.g., 'logs-api-prod') is standard practice."
    )
    index_name = Prompt.ask("Enter index name", default="my-new-index")

    # 4. Prepare Configuration
    settings = recipe.get_settings()
    mappings = recipe.get_mappings()

    # Allow simple overrides for shards/replicas
    console.print("\n[bold]2. Infrastructure Settings:[/bold]")
    console.print(
        "Primary shards dictate write parallelism. Replicas dictate read concurrency and High Availability (HA) resilience."
    )
    if Confirm.ask("Customize shards/replicas?", default=False):
        settings["number_of_shards"] = IntPrompt.ask(
            "Primary Shards", default=settings.get("number_of_shards", 1)
        )
        settings["number_of_replicas"] = IntPrompt.ask(
            "Replica Copies", default=settings.get("number_of_replicas", 1)
        )

    # --- Feature: Dynamic Field Customization ---

    # A. Rename Default Fields
    if recipe.customizable_fields:
        console.print("\n[bold]3. Customize Default Fields:[/]")
        console.print(
            "This recipe provides standard baseline fields. You may rename them to perfectly match your data model's keys."
        )
        for field in recipe.customizable_fields:
            if field in mappings["properties"]:
                new_name = Prompt.ask(f"Rename field '{field}'?", default=field)
                if new_name != field:
                    mappings["properties"][new_name] = mappings["properties"].pop(field)

    # B. Add New Fields
    console.print("\n[bold]4. Add Custom Fields:[/]")
    console.print(
        "Explicitly defining fields ensures Elasticsearch indexes data exactly how your application expects it (e.g., 'keyword' for exact matching, 'text' for full-text search)."
    )
    valid_types = [
        "text",
        "keyword",
        "date",
        "long",
        "integer",
        "boolean",
        "ip",
        "geo_point",
        "nested",
        "object",
    ]

    while True:
        if not Confirm.ask("Add a new field?", default=False):
            break

        field_name = Prompt.ask("Field Name")
        field_type = Prompt.ask("Field Type", choices=valid_types, default="keyword")

        mappings["properties"][field_name] = {"type": field_type}
        console.print(f"[green]Added field '{field_name}' ({field_type})[/]")

    # Construct Final Config
    final_config = {"settings": settings, "mappings": mappings}

    # 5. Preview JSON
    json_str = json.dumps(final_config, indent=2)
    console.print("\n[bold]Configuration Preview:[/]")
    console.print(Syntax(json_str, "json", theme="monokai", line_numbers=False))

    # 6. Confirmation and Creation
    if Confirm.ask(f"\nCreate index [bold cyan]{index_name}[/]?", default=True):
        try:
            result = index_manager.create(index_name, final_config)
            console.print(
                Panel(
                    f"[bold green]Success![/]\nIndex [cyan]{index_name}[/] created.\n"
                    f"Response: {json.dumps(result)}",
                    title="Operation Complete",
                    border_style="green",
                )
            )
        except OperationError as e:
            console.print(f"[bold red]Error:[/] {str(e)}")
            exit(1)
    else:
        console.print("[yellow]Operation cancelled.[/]")


@click.command("fix", no_args_is_help=False)
@click.pass_obj
def fix_indices(client: ElasticsearchClient) -> None:
    """
    Automated diagnostic and remediation wizard for unhealthy indices.

    Scans for Yellow and Red indices, analyzes their allocation explain output,
    and interactively suggests and applies resolutions (e.g. adjust replicas or reroute).
    Requires a TTY. Prefer ``elastro health fix --yes`` off TTY.

    Examples:

    Run the diagnostic wizard (TTY):
    ```bash
    elastro index fix
    ```
    """
    if not stdin_is_tty():
        usage_error("interactive wizard requires a TTY")
    require_client()
    logger.info("index.fix")
    from rich.console import Console
    from rich.panel import Panel
    from rich.prompt import Confirm, Prompt
    from rich.table import Table

    from elastro.core.errors import OperationError
    from elastro.core.index import IndexManager
    from elastro.health.remediation.diagnosis import list_unhealthy_indices
    from elastro.health.remediation.display import render_fix_run_result
    from elastro.health.remediation.fix import run_health_fix

    console = Console()
    index_manager = IndexManager(client)

    click.echo(
        click.style(
            "Deprecation: 'elastro index fix' delegates to 'elastro health fix'. "
            "Prefer: elastro health fix -o table",
            fg="yellow",
        ),
        err=True,
    )

    console.print(
        Panel.fit(
            "[bold red]Elastro Index Health Diagnostics[/]\n"
            "Scanning for Yellow and Red indices in your cluster...",
            border_style="red",
        )
    )

    try:
        unhealthy_indices = list_unhealthy_indices(index_manager)

        if not unhealthy_indices:
            console.print(
                "[bold green]✓ All indices operate smoothly. No unhealthy indices found.[/]"
            )
            return

        table = Table(title="Unhealthy Indices Found")
        table.add_column("Index", style="cyan")
        table.add_column("Health", style="bold")
        table.add_column("Status")

        for idx in unhealthy_indices:
            health = idx.get("health", "unknown")
            color = "yellow" if health == "yellow" else "red"
            table.add_row(
                idx.get("index", "unknown"),
                f"[{color}]{health.upper()}[/{color}]",
                idx.get("status", "unknown"),
            )

        console.print(table)
        console.print()

        fix_result = run_health_fix(
            client,
            interactive=True,
            confirm=lambda prompt, default: Confirm.ask(
                f"   {prompt}", default=default
            ),
            prompt=lambda message: Prompt.ask(f"   {message}"),
        )
        render_fix_run_result(fix_result, output_format="table")
        console.print("\n[bold green]Diagnostics complete.[/]")

    except OperationError as e:
        console.print(f"[bold red]Error:[/] {str(e)}")
        exit(1)
