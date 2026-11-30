"""
Document management commands for the CLI.
"""

import json
import sys
from typing import Any, Optional, Tuple

import rich_click as click

from elastro.cli.completion import complete_indices
from elastro.cli.context import require_client
from elastro.cli.output import format_output
from elastro.core.client import ElasticsearchClient
from elastro.core.document import DocumentManager
from elastro.core.errors import OperationError
from elastro.core.query_builder import SearchFilterParser
from elastro.core.logger import get_logger

logger = get_logger(__name__)


@click.command("index", no_args_is_help=True)
@click.argument("index", type=str, shell_complete=complete_indices)
@click.option("--id", type=str, help="Document ID")
@click.option(
    "--file", type=click.File("r"), help="Path to document file (use '-' for stdin)"
)
@click.option(
    "--refresh/--no-refresh",
    default=True,
    show_default=True,
    help="Refresh the index so the document is immediately searchable",
)
@click.pass_obj
def index_document(
    client: ElasticsearchClient,
    index: str,
    id: Optional[str],
    file: Any,
    refresh: bool,
) -> None:
    """
    Index a document.

    Indexes a single JSON document. You can provide the document body via a file or standard input.

    Examples:

    Index from file:
    ```bash
    elastro doc index my-logs --file ./event.json
    ```

    Index from stdin:
    ```bash
    echo '{"user": "jon", "action": "login"}' | elastro doc index my-logs
    ```

    Specify explicit ID:
    ```bash
    elastro doc index my-logs --id 123 --file ./user.json
    ```
    """
    require_client()
    logger.info("doc.index index=%s id=%s", index, id or "-")
    document_manager = DocumentManager(client)

    # Load document data
    if file:
        document = json.load(file)
    else:
        # Read from stdin if no file provided
        document = json.loads(sys.stdin.read())

    try:
        result = document_manager.index(index, id, document, refresh=refresh)
        output = format_output(result)
        click.echo(output)
        click.echo(f"Document indexed successfully in '{index}'.")
    except OperationError as e:
        click.echo(f"Error indexing document: {str(e)}", err=True)
        exit(1)


@click.command("bulk", no_args_is_help=True)
@click.argument("index", type=str, shell_complete=complete_indices)
@click.option(
    "--file",
    type=click.File("r"),
    required=True,
    help="Path to bulk documents file (use '-' for stdin)",
)
@click.option(
    "--refresh/--no-refresh",
    default=True,
    show_default=True,
    help="Refresh the index so bulked documents are immediately searchable",
)
@click.pass_obj
def bulk_index(
    client: ElasticsearchClient, index: str, file: Any, refresh: bool
) -> None:
    """
    Bulk index documents.

    Indexes multiple documents from a JSON array file.

    Examples:

    Bulk index from a JSON array file:
    ```bash
    elastro doc bulk my-logs --file ./bulk_data.json
    ```
    """
    require_client()
    logger.info("doc.bulk index=%s", index)
    document_manager = DocumentManager(client)

    # Load documents data
    documents = json.load(file)

    if not isinstance(documents, list):
        click.echo("Error: Bulk file must contain a JSON array of documents", err=True)
        exit(1)

    try:
        result = document_manager.bulk_index(index, documents, refresh=refresh)
        output = format_output(result)
        click.echo(output)
        click.echo(f"Bulk indexing completed: {len(documents)} documents processed.")
    except OperationError as e:
        click.echo(f"Error in bulk indexing: {str(e)}", err=True)
        exit(1)


@click.command("get", no_args_is_help=True)
@click.argument("index", type=str, shell_complete=complete_indices)
@click.argument("id", type=str)
@click.pass_obj
def get_document(client: ElasticsearchClient, index: str, id: str) -> None:
    """
    Get a document by ID.

    Retrieves a single document source and metadata.

    Examples:

    Get document by ID:
    ```bash
    elastro doc get my-logs 123
    ```
    """
    require_client()
    logger.info("doc.get index=%s id=%s", index, id)
    document_manager = DocumentManager(client)

    try:
        result = document_manager.get(index, id)
        output = format_output(result)
        click.echo(output)
    except OperationError as e:
        click.echo(f"Error retrieving document: {str(e)}", err=True)
        exit(1)


@click.command("search")
@click.argument("index", type=str, shell_complete=complete_indices)
@click.argument("query", type=str, required=False)
@click.option(
    "--query",
    "query_option",
    type=str,
    default=None,
    help="Query string (alias for the QUERY argument)",
)
@click.option("--size", type=int, default=10, help="Maximum number of results")
@click.option("--from", "from_", type=int, default=0, help="Starting offset")
@click.option(
    "--file", type=click.File("r"), help="Path to query file (use '-' for stdin)"
)
# Top 10 Query Types
@click.option("--match", multiple=True, help="Match query (field=value)")
@click.option("--match-phrase", multiple=True, help="Match phrase query (field=phrase)")
@click.option("--term", multiple=True, help="Term query (field=value)")
@click.option("--terms", multiple=True, help="Terms query (field=val1,val2)")
@click.option("--range", multiple=True, help="Range query (field=op:val)")
@click.option("--prefix", multiple=True, help="Prefix query (field=value)")
@click.option("--wildcard", multiple=True, help="Wildcard query (field=pattern)")
@click.option("--exists", multiple=True, help="Exists query (field)")
@click.option("--ids", multiple=True, help="IDs query (id1,id2)")
@click.option("--fuzzy", multiple=True, help="Fuzzy query (field=value)")
# Excludes
@click.option("--exclude-match", multiple=True, help="Exclude match (must_not)")
@click.option("--exclude-term", multiple=True, help="Exclude term (must_not)")
@click.pass_obj
def search_documents(
    client: ElasticsearchClient,
    index: str,
    query: Optional[str],
    query_option: Optional[str],
    size: int,
    from_: int,
    file: Any,
    match: Tuple[str, ...],
    match_phrase: Tuple[str, ...],
    term: Tuple[str, ...],
    terms: Tuple[str, ...],
    range: Tuple[str, ...],
    prefix: Tuple[str, ...],
    wildcard: Tuple[str, ...],
    exists: Tuple[str, ...],
    ids: Tuple[str, ...],
    fuzzy: Tuple[str, ...],
    exclude_match: Tuple[str, ...],
    exclude_term: Tuple[str, ...],
) -> None:
    """
    Search for documents using explicit flags or a query string.

    Supports combining multiple flags to build a bool query (AND by default).
    Or provide a raw query body via --file.

    Examples:

    Query string:
    ```bash
    elastro doc search my-logs --query 'status:error'
    ```

    Simple match query:
    ```bash
    elastro doc search my-logs --match status=error
    ```

    Combine queries (AND operations):
    ```bash
    elastro doc search my-logs --match status=error --range timestamp=gte:now-1h
    ```

    Use full Query DSL from file:
    ```bash
    elastro doc search my-logs --file ./advanced_query.json
    ```
    """
    require_client()
    logger.info("doc.search index=%s size=%s from=%s", index, size, from_)
    document_manager = DocumentManager(client)
    query = query_option if query_option is not None else query

    # Determine query source
    if file:
        query_body = json.load(file)
    else:
        # Check if any flags set
        # If no flags and no query, default to match_all inside SearchFilterParser
        # If flags set, build bool query.

        # Build the actual query part using SearchFilterParser
        inner_query = SearchFilterParser.build_bool_query(
            must_match=list(match) if match else None,
            must_match_phrase=list(match_phrase) if match_phrase else None,
            must_term=list(term) if term else None,
            must_terms=list(terms) if terms else None,
            must_range=list(range) if range else None,
            must_prefix=list(prefix) if prefix else None,
            must_wildcard=list(wildcard) if wildcard else None,
            must_exists=list(exists) if exists else None,
            must_ids=list(ids) if ids else None,
            must_fuzzy=list(fuzzy) if fuzzy else None,
            exclude_match=list(exclude_match) if exclude_match else None,
            exclude_term=list(exclude_term) if exclude_term else None,
            query_string=query,
        )

        query_body = {"query": inner_query}

    # Add pagination
    options = {"size": size, "from": from_}

    try:
        results = document_manager.search(index, query_body, options)
        output = format_output(results)
        click.echo(output)
    except OperationError as e:
        click.echo(f"Error searching documents: {str(e)}", err=True)
        exit(1)


@click.command("update", no_args_is_help=True)
@click.argument("index", type=str, shell_complete=complete_indices)
@click.argument("id", type=str)
@click.option(
    "--file",
    type=click.File("r"),
    required=True,
    help="Path to document file (use '-' for stdin)",
)
@click.option("--partial", is_flag=True, help="Perform partial update")
@click.pass_obj
def update_document(
    client: ElasticsearchClient, index: str, id: str, file: Any, partial: bool
) -> None:
    """
    Update a document.

    Updates an existing document. Use --partial to update only specific fields.

    Examples:

    Full document replacement:
    ```bash
    elastro doc update my-logs 123 --file ./new_doc.json
    ```

    Partial update (only specified fields):
    ```bash
    elastro doc update my-logs 123 --file ./fields.json --partial
    ```
    """
    require_client()
    logger.info("doc.update index=%s id=%s partial=%s", index, id, partial)
    document_manager = DocumentManager(client)

    # Load document data
    document = json.load(file)

    try:
        result = document_manager.update(index, id, document, partial)
        output = format_output(result)
        click.echo(output)
        click.echo(f"Document '{id}' in index '{index}' updated successfully.")
    except OperationError as e:
        click.echo(f"Error updating document: {str(e)}", err=True)
        exit(1)


@click.command("delete", no_args_is_help=True)
@click.argument("index", type=str, shell_complete=complete_indices)
@click.argument("id", type=str)
@click.option(
    "--dry-run",
    is_flag=True,
    help="Preview deletion without executing (scriptable with -o json)",
)
@click.option(
    "--yes",
    is_flag=True,
    default=False,
    help="Confirm deletion in non-interactive mode",
)
@click.pass_obj
def delete_document(
    client: ElasticsearchClient,
    index: str,
    id: str,
    dry_run: bool,
    yes: bool,
) -> None:
    """
    Delete a document.

    Permanently removes a single document by ID.

    Examples:

    Delete a document by ID:
    ```bash
    elastro doc delete my-logs 123
    elastro -o json doc delete my-logs 123 --dry-run
    ```
    """
    require_client()
    logger.info("doc.delete index=%s id=%s dry_run=%s yes=%s", index, id, dry_run, yes)
    from elastro.cli.deletion import emit_delete_preview, preview_document_delete
    from elastro.cli.errors import stdin_is_tty, usage_error

    if dry_run:
        emit_delete_preview(preview_document_delete(client, index, id))
        return
    if not yes and not stdin_is_tty():
        usage_error("--yes is required in non-interactive mode")

    document_manager = DocumentManager(client)

    try:
        result = document_manager.delete(index, id)
        output = format_output(result)
        click.echo(output)
        click.echo(f"Document '{id}' deleted from index '{index}'.")
    except OperationError as e:
        click.echo(f"Error deleting document: {str(e)}", err=True)
        exit(1)


@click.command("bulk-delete", no_args_is_help=True)
@click.argument("index", type=str, shell_complete=complete_indices)
@click.option(
    "--file",
    type=click.File("r"),
    required=True,
    help="Path to IDs file (use '-' for stdin)",
)
@click.option(
    "--dry-run",
    is_flag=True,
    help="Preview bulk deletion without executing (scriptable with -o json)",
)
@click.option(
    "--yes",
    is_flag=True,
    default=False,
    help="Confirm bulk deletion in non-interactive mode",
)
@click.pass_obj
def bulk_delete(
    client: ElasticsearchClient,
    index: str,
    file: Any,
    dry_run: bool,
    yes: bool,
) -> None:
    """
    Bulk delete documents.

    Deletes multiple documents using a JSON array of IDs.

    Examples:

    Bulk delete using a list of IDs:
    ```bash
    elastro doc bulk-delete my-logs --file ./ids_to_delete.json
    elastro -o json doc bulk-delete my-logs --file ./ids.json --dry-run
    ```
    """
    require_client()
    logger.info("doc.bulk-delete index=%s dry_run=%s yes=%s", index, dry_run, yes)
    from elastro.cli.deletion import emit_delete_preview, preview_bulk_document_delete
    from elastro.cli.errors import stdin_is_tty, usage_error

    try:
        ids = json.load(file)
    except json.JSONDecodeError as exc:
        usage_error(f"Error: IDs file is not valid JSON ({exc})")

    if not isinstance(ids, list):
        usage_error("Error: IDs file must contain a JSON array of document IDs")

    if dry_run:
        emit_delete_preview(preview_bulk_document_delete(client, index, ids))
        return
    if not yes and not stdin_is_tty():
        usage_error("--yes is required in non-interactive mode")

    document_manager = DocumentManager(client)

    try:
        result = document_manager.bulk_delete(index, ids)
        output = format_output(result)
        click.echo(output)
        click.echo(f"Bulk deletion completed: {len(ids)} documents processed.")
    except OperationError as e:
        click.echo(f"Error in bulk deletion: {str(e)}", err=True)
        exit(1)
