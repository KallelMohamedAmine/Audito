"""Command line: run · view · compare · doctor.

Owner: Louay. Minimal version — extend (TASKS.md §6.3 step 4).
"""
from pathlib import Path
from typing import Optional

import typer
from rich.console import Console

from preaudit.config import PRODUCT_NAME, load_settings

app = typer.Typer(help=f"{PRODUCT_NAME}: AI pre-audit against the ANCS Référentiel d'Audit v3.1", no_args_is_help=True)
console = Console()


@app.command()
def run(
    target: Path = typer.Argument(..., exists=True, file_okay=False, help="Repository to audit (read-only)"),
    profile: Optional[str] = typer.Option(None, help="lite | standard | council+"),
    mode: Optional[str] = typer.Option(None, help="detectors | graph | single | council"),
    no_llm: bool = typer.Option(False, "--no-llm", help="Deterministic only, no AI"),
    offline: bool = typer.Option(False, "--offline", help="No network (OSV from cache only)"),
    i_own_this: bool = typer.Option(False, "--i-own-this", help="Skip the ownership prompt"),
    out: Optional[Path] = typer.Option(None, "--out", help="Output folder"),
) -> None:
    """Audit TARGET and write preaudit-out/<run-id>/."""
    if not i_own_this and not typer.confirm("I own this repository or am authorised to audit it"):
        raise typer.Exit(1)
    from preaudit.pipeline import run_audit

    s = load_settings(target=target, profile=profile, mode=mode, no_llm=no_llm or None,
                      offline=offline or None, i_own_this=True, out_dir=out)
    result = run_audit(s)
    console.print(f"[bold]{PRODUCT_NAME}[/] run [cyan]{result.manifest.run_id}[/]: {len(result.findings)} findings")
    console.print(f"Output: {Path(s.out_dir) / result.manifest.run_id}")


@app.command()
def view(run: str = typer.Option("last", help="Run id or 'last'")) -> None:
    """Open the dashboard of a run. TODO (Louay)."""
    console.print("TODO: dashboard not implemented yet")


@app.command()
def compare(run_a: str, run_b: str) -> None:
    """Compare two runs. TODO (Louay)."""
    console.print("TODO: compare not implemented yet")


@app.command()
def doctor() -> None:
    """Check GPU/RAM/Ollama and recommend a model profile."""
    from preaudit.doctor import diagnose

    console.print(diagnose().model_dump())
