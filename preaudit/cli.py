"""Command line: run · view · compare · doctor.

Owner: Louay (TASKS.md §6.3 step 4).
"""
from __future__ import annotations

import sys
import webbrowser
from pathlib import Path
from typing import Optional

import typer
from rich.console import Console
from rich.table import Table

from preaudit.config import CRITICAL_LEVELS, PRODUCT_NAME, WATERMARK_EN, load_settings
from preaudit.models import Finding, RunResult

def _utf8_streams() -> None:
    """Windows consoles default to cp1252: force UTF-8 (with replacement) so accents and arrows never crash."""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass


_utf8_streams()
app = typer.Typer(help=f"{PRODUCT_NAME}: AI pre-audit against the ANCS Référentiel d'Audit v3.1",
                  no_args_is_help=True, add_completion=False)
console = Console()

CRIT_STYLE = {"Critique": "bold red", "Élevée": "red", "Moyenne": "yellow", "Faible": "green"}
OUT_HELP = "Output folder (default: audito-out)"


def _open(path: Path, enabled: bool) -> None:
    if enabled and path.is_file():
        webbrowser.open(path.resolve().as_uri())


def blocking(findings: list[Finding]) -> list[Finding]:
    """CONFIRMED + verified Critique/Élevée findings: what fails --ci and lowers readiness."""
    return [f for f in findings if f.verified and f.verdict == "CONFIRMED" and f.criticality in CRITICAL_LEVELS]


def print_summary(result: RunResult, out_dir: Path) -> None:
    b = result.scoreboard
    counts = "  ".join(f"[{CRIT_STYLE[k]}]{k}: {b.counts.get(k, 0)}[/]" for k in CRIT_STYLE)
    console.print(f"\n[bold]{PRODUCT_NAME}[/] · run [cyan]{result.manifest.run_id}[/] · profile "
                  f"{result.manifest.profile} · mode {result.manifest.mode}")
    console.print(f"Readiness: [bold]{b.readiness_pct:.0f}%[/] of the in-scope controls   {counts}")
    unverified = sum(1 for f in result.findings if not f.verified)
    if unverified:
        console.print(f"[dim]{unverified} finding(s) unverified (citation check failed) — excluded from the score[/]")
    top = sorted((f for f in result.findings if f.verified and f.verdict != "DISMISSED"),
                 key=lambda f: -f.risk_score)[:5]
    if top:
        t = Table(title="Top findings", show_lines=False)
        for col in ("Risk", "Criticité", "ANCS", "Node", "Verdict", "Title"):
            t.add_column(col)
        for f in top:
            t.add_row(f"{f.risk_score:.0f}", f"[{CRIT_STYLE.get(f.criticality, '')}]{f.criticality}[/]",
                      f.ancs_control, f.node_id, f.verdict, f.title)
        console.print(t)
    dismissed = [f for f in result.findings if f.verdict == "DISMISSED"]
    if dismissed:
        console.print(f"[green]{len(dismissed)} false positive(s) dismissed by the Defender[/] (kept in the report)")
    console.print(f"Output: {out_dir}")
    console.print(f"[dim]{WATERMARK_EN}[/]")


def print_warnings(out_dir: Path, limit: int = 5) -> None:
    import json

    try:
        warnings = json.loads((out_dir / "warnings.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return
    if warnings:
        console.print(f"[yellow]{len(warnings)} warning(s)[/] (all in warnings.json and the dashboard):")
        for w in warnings[:limit]:
            console.print(f"  [yellow]•[/] {w}")


@app.command()
def run(
    target: Path = typer.Argument(..., exists=True, file_okay=False, help="Repository to audit (read-only)"),
    profile: Optional[str] = typer.Option(None, help="lite | standard | council+"),
    mode: Optional[str] = typer.Option(None, help="detectors | graph | single | council"),
    no_llm: bool = typer.Option(False, "--no-llm", help="Deterministic only, no AI"),
    offline: bool = typer.Option(False, "--offline", help="No network (OSV from cache only)"),
    i_own_this: bool = typer.Option(False, "--i-own-this", help="Skip the ownership prompt"),
    policy: Optional[Path] = typer.Option(None, "--policy", exists=True, dir_okay=False, help="Policy PDF/MD"),
    ci: bool = typer.Option(False, "--ci", help="Exit 1 if a CONFIRMED Critique/Élevée finding exists"),
    out: Optional[Path] = typer.Option(None, "--out", help=OUT_HELP),
    max_council: Optional[int] = typer.Option(None, "--max-council", min=0,
                                              help="Max candidates sent to the AI council (worst first; default 15)"),
    open_browser: bool = typer.Option(True, "--open/--no-open", help="Open the dashboard when done"),
) -> None:
    """Audit TARGET and write audito-out/<run-id>/. The tool never modifies TARGET."""
    if not i_own_this and not typer.confirm(
            f"I own {target.resolve()} or am authorised to audit it (logged with git remote + commit)"):
        console.print("[red]Audit cancelled: ownership not attested.[/]")
        raise typer.Exit(2)
    from preaudit.pipeline import run_audit

    s = load_settings(target=target, profile=profile, mode=mode, no_llm=no_llm or None,
                      offline=offline or None, i_own_this=True, policy=policy, ci=ci or None, out_dir=out,
                      max_council_findings=max_council)
    with console.status("Auditing…") as status:
        result = run_audit(s, progress=lambda msg: status.update(f"[bold]{msg}"))
    out_dir = Path(s.out_dir) / result.manifest.run_id
    print_summary(result, out_dir)
    print_warnings(out_dir)
    _open(out_dir / "dashboard.html", open_browser and not s.ci)
    if s.ci and blocking(result.findings):
        console.print(f"[bold red]CI gate: {len(blocking(result.findings))} confirmed Critique/Élevée finding(s)[/]")
        raise typer.Exit(1)


@app.command()
def view(
    run_ref: str = typer.Option("last", "--run", help="Run id, run folder, or 'last'"),
    out: Path = typer.Option(Path("audito-out"), "--out", help=OUT_HELP),
    open_browser: bool = typer.Option(True, "--open/--no-open"),
) -> None:
    """Open the dashboard of a past run."""
    from preaudit.store import RunNotFoundError, resolve_run

    try:
        run_dir = resolve_run(run_ref, out)
    except RunNotFoundError as e:
        console.print(f"[red]{e}[/]")
        raise typer.Exit(2) from e
    dash = run_dir / "dashboard.html"
    console.print(f"Dashboard: {dash}")
    _open(dash, open_browser)


@app.command()
def compare(
    run_a: str = typer.Argument(..., help="Earlier run (id, folder or 'last')"),
    run_b: str = typer.Argument(..., help="Later run (id, folder or 'last')"),
    out: Path = typer.Option(Path("audito-out"), "--out", help=OUT_HELP),
    open_browser: bool = typer.Option(True, "--open/--no-open"),
) -> None:
    """Before/after: which findings closed, which are new, how readiness moved."""
    from preaudit.compare import compare_runs, write_compare
    from preaudit.store import RunNotFoundError, load_run, resolve_run

    try:
        a, b = load_run(run_a, out), load_run(run_b, out)
        dir_b = resolve_run(run_b, out)
    except RunNotFoundError as e:
        console.print(f"[red]{e}[/]")
        raise typer.Exit(2) from e
    name = lambda r: Path(r.manifest.target_root or "").name  # noqa: E731
    if name(a) != name(b):
        console.print(f"[yellow]These runs audit different folders ({name(a)} vs {name(b)}); "
                      "the comparison may not be meaningful.[/]")
    res = compare_runs(a, b)
    t = Table(title=f"{res.run_a} → {res.run_b}")
    for col in ("Status", "Finding", "ANCS", "Node", "Risk A", "Risk B"):
        t.add_column(col)
    for f in res.closed:
        t.add_row("[green]closed[/]", f.title, f.ancs_control, f.node_id, f"{f.risk_score:.0f}", "—")
    for fa, fb in res.persisting:
        t.add_row("[yellow]persisting[/]", fb.title, fb.ancs_control, fb.node_id,
                  f"{fa.risk_score:.0f}", f"{fb.risk_score:.0f}")
    for f in res.new:
        t.add_row("[red]new[/]", f.title, f.ancs_control, f.node_id, "—", f"{f.risk_score:.0f}")
    console.print(t)
    console.print(f"Readiness: {res.readiness_a:.0f}% → [bold]{res.readiness_b:.0f}%[/] "
                  f"({res.readiness_b - res.readiness_a:+.0f} pts)")
    page = write_compare(res, a, b, dir_b / f"compare_{a.manifest.run_id}.html")
    console.print(f"Compare page: {page}")
    _open(page, open_browser)


@app.command()
def doctor() -> None:
    """Check GPU/RAM/Ollama and recommend a model profile."""
    from preaudit.doctor import diagnose

    rep = diagnose()
    t = Table(title=f"{PRODUCT_NAME} doctor", show_header=False)
    t.add_row("GPU", f"{rep.gpu_name or 'none detected'}" + (f" ({rep.vram_gb:.1f} GB VRAM)" if rep.vram_gb else ""))
    t.add_row("RAM", f"{rep.ram_gb:.1f} GB")
    t.add_row("Ollama", "[green]running[/]" if rep.ollama_ok else "[red]not reachable[/]")
    t.add_row("Models pulled", ", ".join(rep.models_pulled) or "—")
    if rep.missing_models:
        t.add_row("Missing", "[yellow]" + ", ".join(rep.missing_models) + "[/]")
    t.add_row("Recommended profile", f"[bold]{rep.recommended_profile}[/]")
    console.print(t)
    for note in rep.notes:
        console.print(f"• {note}")
    for m in rep.missing_models:
        console.print(f"  ollama pull {m}")
