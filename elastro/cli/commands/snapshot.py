from typing import Any, Optional

import rich_click as click
from rich import box
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from elastro.cli.context import require_client
from elastro.cli.errors import (
    confirm_or_exit,
    exit_from_exception,
    stdin_is_tty,
    usage_error,
)
from elastro.core.client import ElasticsearchClient
from elastro.core.errors import OperationError
from elastro.core.logger import get_logger
from elastro.core.snapshot import SnapshotManager

console = Console()
error_console = Console(stderr=True)
logger = get_logger(__name__)


@click.group("snapshot")
def snapshot_group() -> None:
    """Manage Snapshots and Repositories."""
    pass


# --- REPOSITORY COMMANDS (Sub-group) ---


@snapshot_group.group("repo")
def repo_group() -> None:
    """Manage Snapshot Repositories."""
    pass


@repo_group.command("list")
@click.pass_obj
def list_repositories(client: ElasticsearchClient) -> None:
    """
    List all snapshot repositories.

    Shows the configured snapshot repositories (e.g. fs, s3).

    Examples:

    List configured repositories:
    ```bash
    elastro snapshot repo list
    ```
    """
    require_client()
    logger.info("snapshot.repo.list")
    manager = SnapshotManager(client)
    try:
        repos = manager.list_repositories()

        table = Table(title="Snapshot Repositories", box=box.ROUNDED)
        table.add_column("Name", style="cyan")
        table.add_column("Type", style="green")
        table.add_column(
            "Location", style="dim"
        )  # Assumes FS/S3 usually has 'location' or 'bucket'

        for name, details in repos.items():
            type_ = details.get("type", "unknown")
            settings = details.get("settings", {})
            location = settings.get("location") or settings.get("bucket") or ""
            table.add_row(name, type_, location)

        console.print(table)
    except OperationError as e:
        error_console.print(f"[bold red]Error listing repositories:[/] {str(e)}")
        exit(1)


@repo_group.command("create", no_args_is_help=True)
@click.argument("name", type=str)
@click.argument("type", type=str)  # fs, s3, etc
@click.option(
    "--setting",
    "-s",
    multiple=True,
    help="Repo settings key=value (e.g. location=/tmp)",
)
@click.pass_obj
def create_repository(
    client: ElasticsearchClient, name: str, type: str, setting: Any
) -> None:
    """
    Create a snapshot repository.

    Registers a new repository for storing snapshots. Common types are 'fs' (FileSystem) and 's3'.

    Examples:

    Create a FileSystem repository:
    ```bash
    elastro snapshot repo create my_backup fs --setting location=/mnt/backups
    ```

    Create an S3 repository:
    ```bash
    elastro snapshot repo create s3_backup s3 --setting bucket=my-bucket --setting region=us-east-1
    ```
    """
    require_client()
    logger.info("snapshot.repo.create name=%s type=%s", name, type)
    manager = SnapshotManager(client)

    # Parse settings
    settings_dict = {}
    for s in setting:
        if "=" in s:
            k, v = s.split("=", 1)
            settings_dict[k] = v

    try:
        if manager.create_repository(name, type, settings_dict):
            console.print(f"[bold green]Repository '{name}' created.[/]")
        else:
            console.print("[yellow]Creation not acknowledged.[/]")
    except OperationError as e:
        error_console.print(f"[bold red]Error creating repository:[/] {str(e)}")
        exit(1)


@repo_group.command("delete", no_args_is_help=True)
@click.argument("name", type=str)
@click.option(
    "--dry-run",
    is_flag=True,
    help="Preview deletion without executing (scriptable with -o json)",
)
@click.option("--yes", is_flag=True, help="Skip confirmation (required off TTY)")
@click.pass_obj
def delete_repository(
    client: ElasticsearchClient,
    name: str,
    dry_run: bool,
    yes: bool,
) -> None:
    """
    Delete a snapshot repository.

    Unregisters a repository. This does NOT delete the actual snapshot data from storage, only the reference.

    Examples:

    Delete a repository definition:
    ```bash
    elastro snapshot repo delete my_backup --yes
    elastro -o json snapshot repo delete my_backup --dry-run
    ```
    """
    require_client()
    logger.info("snapshot.repo.delete name=%s dry_run=%s yes=%s", name, dry_run, yes)
    from elastro.cli.deletion import (
        emit_delete_preview,
        preview_snapshot_repository_delete,
    )

    if dry_run:
        emit_delete_preview(preview_snapshot_repository_delete(client, name))
        return

    confirm_or_exit(f"Delete repository '{name}'?", yes=yes)
    manager = SnapshotManager(client)

    try:
        if manager.delete_repository(name):
            console.print(f"[bold green]Repository '{name}' deleted.[/]")
        else:
            console.print("[yellow]Deletion not acknowledged.[/]")
    except OperationError as e:
        error_console.print(f"[bold red]Error deleting repository:[/] {str(e)}")
        exit(1)


# --- SNAPSHOT COMMANDS ---


@snapshot_group.command("list", no_args_is_help=True)
@click.argument("repository", type=str)
@click.pass_obj
def list_snapshots(client: ElasticsearchClient, repository: str) -> None:
    """
    List snapshots in a repository.

    Shows details of all snapshots stored in the specified repository.

    Examples:

    List snapshots in a repository:
    ```bash
    elastro snapshot list my_backup
    ```
    """
    require_client()
    logger.info("snapshot.list repository=%s", repository)
    manager = SnapshotManager(client)
    try:
        snapshots = manager.list_snapshots(repository)

        table = Table(title=f"Snapshots in '{repository}'", box=box.ROUNDED)
        table.add_column("Snapshot", style="cyan")
        table.add_column("State", style="green")
        table.add_column("Indices", justify="right")
        table.add_column("Start Time", style="dim")

        for s in snapshots:
            name = s.get("snapshot")
            state = s.get("state")
            indices = len(s.get("indices", []))
            start = s.get("start_time")

            style = "green" if state == "SUCCESS" else "red"

            table.add_row(name, f"[{style}]{state}[/]", str(indices), start)

        console.print(table)
    except OperationError as e:
        error_console.print(f"[bold red]Error listing snapshots:[/] {str(e)}")
        exit(1)


@snapshot_group.command("create", no_args_is_help=True)
@click.argument("repository", type=str)
@click.argument("snapshot", type=str)
@click.option("--indices", default="_all", help="Indices to snapshot")
@click.option("--wait", is_flag=True, help="Wait for completion")
@click.pass_obj
def create_snapshot(
    client: ElasticsearchClient,
    repository: str,
    snapshot: str,
    indices: str,
    wait: bool,
) -> None:
    """
    Create a snapshot.

    Takes a snapshot of specified indices (default: all) and stores it in the repository.

    Examples:

    Snapshot all indices:
    ```bash
    elastro snapshot create my_backup snap_1
    ```

    Snapshot specific indices:
    ```bash
    elastro snapshot create my_backup snap_users --indices "users,logs-*"
    ```
    """
    require_client()
    logger.info(
        "snapshot.create repository=%s snapshot=%s indices=%s wait=%s",
        repository,
        snapshot,
        indices,
        wait,
    )
    manager = SnapshotManager(client)
    try:
        resp = manager.create_snapshot(
            repository, snapshot, indices=indices, wait_for_completion=wait
        )
        if wait:
            # Full response with snapshot info usually
            snap_info = resp.get("snapshot", {})
            state = snap_info.get("state", "UNKNOWN")
            console.print(
                f"[bold green]Snapshot '{snapshot}' created (State: {state}).[/]"
            )
        else:
            # Basic accepted response
            console.print(f"[bold green]Snapshot '{snapshot}' creation started.[/]")
    except OperationError as e:
        error_console.print(f"[bold red]Error creating snapshot:[/] {str(e)}")
        exit(1)


def _run_restore(
    manager: SnapshotManager,
    *,
    repository: str,
    snapshot: str,
    indices: str,
    rename_pattern: Optional[str],
    rename_replacement: Optional[str],
    yes: bool,
) -> None:
    confirm_or_exit(
        f"Restore snapshot '{snapshot}' from '{repository}' (indices={indices})?",
        yes=yes,
    )
    try:
        resp = manager.restore_snapshot(
            repository,
            snapshot,
            indices=indices,
            rename_pattern=rename_pattern,
            rename_replacement=rename_replacement,
            wait_for_completion=False,
        )
        if resp.get("accepted", False):
            console.print("[bold green]Restore operation accepted.[/]")
        else:
            console.print("[bold green]Restore started.[/]")
    except OperationError as e:
        error_console.print(f"[bold red]Error restoring snapshot:[/] {str(e)}")
        exit(1)


@snapshot_group.command("restore")
@click.argument("repository", required=False)
@click.argument("snapshot", required=False)
@click.option("--indices", default="_all", help="Indices to restore")
@click.option("--rename-pattern", help="Regex pattern for index renaming")
@click.option("--rename-replacement", help="Replacement string for renamed indices")
@click.option("--yes", is_flag=True, help="Skip confirmation (required off TTY)")
@click.pass_obj
def restore_snapshot(
    client: ElasticsearchClient,
    repository: Optional[str],
    snapshot: Optional[str],
    indices: str,
    rename_pattern: Optional[str],
    rename_replacement: Optional[str],
    yes: bool,
) -> None:
    """
    Restore a snapshot.

    Restores indices from a snapshot.
    If repository or snapshot is omitted, launches an interactive TTY wizard.

    Examples:

    Launch Interactive Restore Wizard (TTY):
    ```bash
    elastro snapshot restore
    ```

    Direct restore (``--yes`` required off TTY):
    ```bash
    elastro snapshot restore my_backup snap_1 --indices "logs-*" --yes
    ```
    """
    require_client()
    logger.info(
        "snapshot.restore repository=%s snapshot=%s indices=%s yes=%s",
        repository or "-",
        snapshot or "-",
        indices,
        yes,
    )
    manager = SnapshotManager(client)
    from rich.prompt import Prompt

    if not repository or not snapshot:
        if not stdin_is_tty():
            usage_error(
                "Error: repository and snapshot are required in non-interactive mode"
            )
        console.print(Panel("🧙 [bold blue]Restore Wizard[/]", border_style="blue"))
        console.print("\n[bold]Repository Configuration:[/bold]")
        try:
            repos_dict = manager.list_repositories()
        except Exception as exc:
            exit_from_exception(exc, logger=logger, action="list repositories")

        repo_names = list(repos_dict.keys())
        if not repo_names:
            console.print("[yellow]No repositories found.[/]")
            return

        if not repository:
            console.print("\nAvailable Repositories:")
            for i, r in enumerate(repo_names):
                console.print(f"  {i + 1}. {r}")

            repo_idx = int(Prompt.ask("Select Repository", default="1")) - 1
            repository = repo_names[repo_idx]

        if not snapshot:
            console.print(f"\nFetching snapshots from [bold]{repository}[/]...")
            try:
                snaps = manager.list_snapshots(repository)
            except Exception as exc:
                exit_from_exception(exc, logger=logger, action="list snapshots")

            if not snaps:
                console.print("[yellow]No snapshots found in repository.[/]")
                return

            snaps.sort(key=lambda x: x.get("start_time_in_millis", 0), reverse=True)
            console.print("\nRecent Snapshots:")
            limit = min(10, len(snaps))
            for i in range(limit):
                s = snaps[i]
                console.print(
                    f"  {i + 1}. {s['snapshot']} ({s['state']}, {len(s['indices'])} indices)"
                )

            snap_idx = int(Prompt.ask("Select Snapshot", default="1")) - 1
            snapshot = snaps[snap_idx]["snapshot"]

    _run_restore(
        manager,
        repository=str(repository),
        snapshot=str(snapshot),
        indices=indices,
        rename_pattern=rename_pattern,
        rename_replacement=rename_replacement,
        yes=yes,
    )


@snapshot_group.command("delete", no_args_is_help=True)
@click.argument("repository", type=str)
@click.argument("snapshot", type=str)
@click.option(
    "--dry-run",
    is_flag=True,
    help="Preview deletion without executing (scriptable with -o json)",
)
@click.option("--yes", is_flag=True, help="Skip confirmation (required off TTY)")
@click.pass_obj
def delete_snapshot(
    client: ElasticsearchClient,
    repository: str,
    snapshot: str,
    dry_run: bool,
    yes: bool,
) -> None:
    """
    Delete a snapshot.

    Permanently deletes a snapshot from the repository.

    Examples:

    Delete a snapshot:
    ```bash
    elastro snapshot delete my_backup snap_old --yes
    elastro -o json snapshot delete my_backup snap_old --dry-run
    ```
    """
    require_client()
    logger.info(
        "snapshot.delete repository=%s snapshot=%s dry_run=%s yes=%s",
        repository,
        snapshot,
        dry_run,
        yes,
    )
    from elastro.cli.deletion import emit_delete_preview, preview_snapshot_delete

    if dry_run:
        emit_delete_preview(preview_snapshot_delete(client, repository, snapshot))
        return

    confirm_or_exit(
        f"Permanently delete snapshot '{snapshot}' from repository '{repository}'?",
        yes=yes,
    )
    manager = SnapshotManager(client)

    try:
        if manager.delete_snapshot(repository, snapshot):
            console.print(
                f"[bold green]Snapshot '{snapshot}' deleted from '{repository}'.[/]"
            )
        else:
            console.print("[yellow]Deletion not acknowledged.[/]")
    except OperationError as e:
        error_console.print(f"[bold red]Error deleting snapshot:[/] {str(e)}")
        exit(1)
