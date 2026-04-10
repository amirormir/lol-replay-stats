"""Typer CLI for lol-stats."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated, Optional

import typer
from rich.console import Console
from rich.syntax import Syntax

app = typer.Typer(help="Parse League of Legends .rofl replays and get enriched stats.")
console = Console()


@app.command()
def parse(
    path: Annotated[Path, typer.Argument(help="Path to a .rofl replay file")],
    raw: Annotated[bool, typer.Option("--raw", help="Output raw metadata instead of enriched stats")] = False,
    output: Annotated[Optional[Path], typer.Option("-o", "--output", help="Write JSON to file instead of stdout")] = None,
) -> None:
    """Parse a .rofl file and display enriched scoreboard stats."""
    import json

    from .parser import RoflParseError, parse_rofl
    from .stats import enrich

    try:
        metadata = parse_rofl(path)
    except RoflParseError as e:
        console.print(f"[red]Error:[/red] {e}")
        raise typer.Exit(code=1) from e
    except FileNotFoundError:
        console.print(f"[red]Error:[/red] File not found: {path}")
        raise typer.Exit(code=1)

    if raw:
        result = json.dumps(metadata, indent=2, ensure_ascii=False)
    else:
        game_stats = enrich(metadata)
        result = game_stats.model_dump_json(indent=2)

    if output:
        output.write_text(result, encoding="utf-8")
        console.print(f"[green]Written to {output}[/green]")
    else:
        console.print(Syntax(result, "json", theme="monokai"))


@app.command()
def serve(
    host: Annotated[str, typer.Option(help="Bind address")] = "0.0.0.0",
    port: Annotated[int, typer.Option(help="Port")] = 8000,
) -> None:
    """Start the FastAPI server."""
    import uvicorn

    console.print(f"[green]Starting server on {host}:{port}[/green]")
    uvicorn.run("lol_replay_stats.api:app", host=host, port=port, reload=False)


if __name__ == "__main__":
    app()
