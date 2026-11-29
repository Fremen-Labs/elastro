import json
from typing import Any, Dict

import rich_click as click
from rich.console import Console
from rich.panel import Panel
from rich.prompt import Confirm, IntPrompt, Prompt

from elastro.cli.completion import complete_templates
from elastro.cli.context import require_client
from elastro.cli.errors import confirm_or_exit, stdin_is_tty, usage_error
from elastro.core.client import ElasticsearchClient
from elastro.core.errors import OperationError
from elastro.core.logger import get_logger
from elastro.utils.templates import TemplateManager

console = Console()
error_console = Console(stderr=True)
logger = get_logger(__name__)


@click.group("template")
def template_group() -> None:
    """Manage index and component templates."""
    pass


@template_group.command("list")
@click.option(
    "--type",
    type=click.Choice(["index", "component"]),
    default="index",
    help="Template type",
)
@click.option("--name", type=str, help="Template name pattern")
@click.pass_obj
def list_templates(client: ElasticsearchClient, type: str, name: str) -> None:
    """
    List templates.

    Lists all index or component templates, optionally filtering by name.

    Examples:

    List all index templates:
    ```bash
    elastro template list
    ```

    List component templates:
    ```bash
    elastro template list --type component
    ```
    """
    require_client()
    logger.info("template.list type=%s name=%s", type, name or "*")
    manager = TemplateManager(client)
    try:
        result = manager.list(template_type=type, name=name)
        click.echo(json.dumps(result, indent=2))
    except OperationError as e:
        click.echo(f"Error listing templates: {str(e)}", err=True)
        exit(1)


@template_group.command("get", no_args_is_help=True)
@click.argument("name", type=str, shell_complete=complete_templates)
@click.option(
    "--type",
    type=click.Choice(["index", "component"]),
    default="index",
    help="Template type",
)
@click.pass_obj
def get_template(client: ElasticsearchClient, name: str, type: str) -> None:
    """
    Get a template.

    Retrieves the definition of a specific template.

    Examples:

    Get definition of a specific template:
    ```bash
    elastro template get my-template
    ```
    """
    require_client()
    logger.info("template.get name=%s type=%s", name, type)
    manager = TemplateManager(client)
    try:
        result = manager.get(name, template_type=type)
        click.echo(json.dumps(result, indent=2))
    except OperationError as e:
        click.echo(f"Error getting template: {str(e)}", err=True)
        exit(1)


@template_group.command("delete", no_args_is_help=True)
@click.argument("name", type=str, shell_complete=complete_templates)
@click.option(
    "--type",
    type=click.Choice(["index", "component"]),
    default="index",
    help="Template type",
)
@click.option("--force", is_flag=True, help="Force deletion")
@click.option("--yes", is_flag=True, help="Skip confirmation (required off TTY)")
@click.option(
    "--dry-run",
    is_flag=True,
    help="Preview deletion without executing (scriptable with -o json)",
)
@click.pass_obj
def delete_template(
    client: ElasticsearchClient,
    name: str,
    type: str,
    force: bool,
    yes: bool,
    dry_run: bool,
) -> None:
    """
    Delete a template.

    Permanently removes a template.

    Examples:

    Delete a template:
    ```bash
    elastro template delete my-template --yes
    elastro -o json template delete my-template --dry-run
    ```
    """
    require_client()
    logger.info(
        "template.delete name=%s type=%s force=%s yes=%s dry_run=%s",
        name,
        type,
        force,
        yes,
        dry_run,
    )
    from elastro.cli.deletion import emit_delete_preview, preview_template_delete

    if dry_run:
        emit_delete_preview(preview_template_delete(client, name, template_type=type))
        return

    confirm_or_exit(f"Delete {type} template '{name}'?", yes=yes or force)
    manager = TemplateManager(client)

    try:
        if manager.delete(name, template_type=type):
            click.echo(f"Template '{name}' deleted.")
        else:
            click.echo("Deletion not acknowledged.")
    except OperationError as e:
        click.echo(f"Error deleting template: {str(e)}", err=True)
        exit(1)


@template_group.command("create", no_args_is_help=True)
@click.argument("name", type=str)
@click.option(
    "--file",
    type=click.File("r"),
    required=True,
    help="Template definition file (use '-' for stdin)",
)
@click.option(
    "--type",
    type=click.Choice(["index", "component"]),
    default="index",
    help="Template type",
)
@click.pass_obj
def create_template(
    client: ElasticsearchClient, name: str, file: Any, type: str
) -> None:
    """
    Create a template from file.

    Creates or updates a template using a JSON definition file.

    Examples:

    Create a template from a JSON file:
    ```bash
    elastro template create my-template --file ./template.json
    ```
    """
    require_client()
    logger.info("template.create name=%s type=%s", name, type)
    manager = TemplateManager(client)

    body = json.load(file)

    try:
        if manager.create(name, body, template_type=type):
            click.echo(f"Template '{name}' created.")
        else:
            click.echo("Creation not acknowledged.")
    except OperationError as e:
        click.echo(f"Error creating template: {str(e)}", err=True)
        exit(1)


@template_group.command("wizard")
@click.pass_obj
def wizard(client: ElasticsearchClient) -> None:
    """
    Interactive TTY template builder wizard.

    Guides you through creating a new component or index template.
    Off TTY it exits 2.

    Examples:

    Launch the interactive template wizard (TTY):
    ```bash
    elastro template wizard
    ```
    """
    if not stdin_is_tty():
        usage_error("interactive wizard requires a TTY")
    require_client()
    logger.info("template.wizard")
    manager = TemplateManager(client)

    console.print(Panel.fit("🧙‍♂️ Index Architect Wizard", style="bold blue"))

    console.print("\n[bold]Template Type:[/bold]")
    console.print(
        "  [bold cyan]Component Templates[/] are Lego blocks. They define reusable mappings or settings that can be attached to multiple templates."
    )
    console.print(
        "  [bold cyan]Index Templates[/] are blueprints. They dictate exactly how new indices should be created based on an index pattern (e.g., 'logs-*')."
    )

    # 1. Choose Type
    template_type = Prompt.ask(
        "\nWhat do you want to build?",
        choices=["component", "index"],
        default="component",
    )

    name = Prompt.ask("Name of the template")

    settings: Dict[str, Any] = {}
    mappings: Dict[str, Any] = {"properties": {}}
    aliases: Dict[str, Any] = {}

    # 2. Settings Wizard
    console.print("\n[bold]Settings (Optional):[/bold]")
    console.print(
        "Settings configure the physical infrastructure of the backing indices, such as shard allocation and compression codecs."
    )
    if Confirm.ask("Configure Settings? (shards, replicas, codec)"):
        shards = IntPrompt.ask("Number of shards", default=1)
        replicas = IntPrompt.ask("Number of replicas", default=1)
        settings["number_of_shards"] = shards
        settings["number_of_replicas"] = replicas

        if Confirm.ask("Add Codec (compression)?"):
            codec = Prompt.ask(
                "Codec",
                choices=["default", "best_compression"],
                default="best_compression",
            )
            settings["codec"] = codec

    # 3. Mappings Wizard
    console.print("\n[bold]Mappings (Optional):[/bold]")
    console.print(
        "Mappings enforce a strict data schema, converting arbitrary JSON into strongly-typed columnar formats optimized for aggregations and search."
    )
    if Confirm.ask("Configure Mappings?"):
        while True:
            if not Confirm.ask("Add a field?"):
                break
            field_name = Prompt.ask("Field Name")
            field_type = Prompt.ask(
                "Field Type",
                choices=["text", "keyword", "long", "integer", "date", "boolean", "ip"],
                default="keyword",
            )
            mappings["properties"][field_name] = {"type": field_type}

    # 4. Final Assembly
    body: Dict[str, Any] = {}
    if template_type == "component":
        body["template"] = {}
        if settings:
            body["template"]["settings"] = settings
        if mappings["properties"]:
            body["template"]["mappings"] = mappings
    else:
        # Index Template
        patterns = Prompt.ask("Index Patterns (comma separated)").split(",")
        body["index_patterns"] = [p.strip() for p in patterns]
        body["template"] = {}
        if settings:
            body["template"]["settings"] = settings
        if mappings["properties"]:
            body["template"]["mappings"] = mappings

        # Composed Of
        if Confirm.ask("Compose of existing components?"):
            comps = Prompt.ask("Component names (comma separated)").split(",")
            body["composed_of"] = [c.strip() for c in comps]

    # Preview
    console.print(
        Panel(json.dumps(body, indent=2), title="Preview", border_style="green")
    )

    if Confirm.ask("Deploy to Cluster?"):
        try:
            if manager.create(name, body, template_type=template_type):
                console.print(
                    f"[bold green]Success![/] {template_type} template '{name}' created."
                )
            else:
                console.print("[bold red]Failed.[/] Not acknowledged.")
        except Exception as e:
            error_console.print(f"[bold red]Error:[/]{str(e)}")
            exit(1)
