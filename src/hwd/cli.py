"""hwd: command line of Hardware Dossier."""

from __future__ import annotations

import json
import re
import sys
import unicodedata
from importlib import resources
from pathlib import Path
from string import Template

import click

from . import __version__, dfm, hook, kicad, lock, render
from .check import run_checks
from .i18n import label, msg
from .model import CONFIG_FILE, Dossier
from .schemas import SCHEMAS, schema as get_schema

SEVERITY_ORDER = {"error": 0, "warning": 1, "info": 2}
SEVERITY_COLOR = {"error": "red", "warning": "yellow", "info": "cyan"}


def _template(name: str, **values) -> str:
    text = resources.files("hwd").joinpath(f"templates/{name}").read_text(encoding="utf-8")
    return Template(text).safe_substitute(**values)


def _localized(name: str, lang: str) -> str:
    stem, ext = name.rsplit(".", 1)
    return f"{stem}.{lang}.{ext}"


def slugify(text: str) -> str:
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:60] or "untitled"


def _open(ctx: click.Context) -> Dossier:
    d = Dossier.open(ctx.obj["start"])
    if not d:
        click.echo(msg("en", "no_dossier"), err=True)
        sys.exit(2)
    return d


@click.group(context_settings={"help_option_names": ["-h", "--help"]})
@click.option("-C", "--root", type=click.Path(file_okay=False, path_type=Path), help="Dossier folder (default: current).")
@click.version_option(__version__, prog_name="hwd")
@click.pass_context
def main(ctx: click.Context, root: Path | None) -> None:
    """Hardware Dossier: checks, phase locks and generated docs for hardware design repositories."""
    ctx.obj = {"start": root or Path.cwd()}


# ---- check ------------------------------------------------------------------
@main.command()
@click.option("--strict", is_flag=True, help="Fail on warnings too.")
@click.option("--no-kicad", is_flag=True, help="Skip everything that needs kicad-cli.")
@click.option("--format", "fmt", type=click.Choice(["text", "json"]), default="text")
@click.pass_context
def check(ctx: click.Context, strict: bool, no_kicad: bool, fmt: str) -> None:
    """Verify the dossier: formats, references, coverage, locks, generated content and KiCad."""
    d = _open(ctx)
    findings = sorted(run_checks(d, use_kicad=not no_kicad), key=lambda f: (SEVERITY_ORDER[f.severity], f.file or "", f.line or 0))
    if fmt == "json":
        click.echo(json.dumps([f.__dict__ for f in findings], ensure_ascii=False, indent=2))
    else:
        for f in findings:
            sev = click.style(f"{label(d.lang, 'severity.' + f.severity):7}", fg=SEVERITY_COLOR[f.severity])
            loc = f"{f.location()}  " if f.location() else ""
            click.echo(f"{sev} {loc}[{f.code}] {f.message}")
        counts = {s: sum(f.severity == s for f in findings) for s in SEVERITY_ORDER}
        click.echo(msg(d.lang, "summary", e=counts["error"], w=counts["warning"], i=counts["info"]))
    errors = any(f.severity == "error" for f in findings)
    warnings = any(f.severity == "warning" for f in findings)
    sys.exit(1 if errors or (strict and warnings) else 0)


# ---- render -------------------------------------------------------------------
@main.command(name="render")
@click.option("--check", "only_check", is_flag=True, help="Only report what is out of date (exit 1).")
@click.pass_context
def render_cmd(ctx: click.Context, only_check: bool) -> None:
    """Regenerate the hwd blocks in Markdown files and the KiCad design rules."""
    d = _open(ctx)
    stale = render.stale_files(d)
    target, expected, current = render.dfm_state(d)
    problems = 0
    for path, (_, errors, _) in stale.items():
        for spec, line, err in errors:
            click.echo(f"{d.rel(path)}:{line}  {spec}: {err}", err=True)
            problems += 1
    dfm_stale = expected is not None and current != expected
    if dfm_stale and current is not None and not dfm.is_generated(current):
        click.echo(msg(d.lang, "dfm_handwritten", path=d.rel(target)), err=True)
        problems += 1
        dfm_stale = False
    changed = [p for p, (new, _, old) in stale.items() if new != old]
    if only_check:
        for p in changed:
            click.echo(d.rel(p))
        if dfm_stale:
            click.echo(d.rel(target))
        sys.exit(1 if changed or dfm_stale or problems else 0)
    for p in changed:
        p.write_text(stale[p][0], encoding="utf-8")
    if dfm_stale:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(expected, encoding="utf-8")
        changed.append(target)
    if changed:
        click.echo(msg(d.lang, "rendered", files=", ".join(d.rel(p) for p in changed)))
    else:
        click.echo(msg(d.lang, "render_clean"))
    sys.exit(1 if problems else 0)


# ---- approve / diff / status ----------------------------------------------------
def _interactive() -> bool:
    """A person at a terminal: stdin and stdout are both terminals. AI agents run commands without one."""
    try:
        return sys.stdin.isatty() and sys.stdout.isatty()
    except (AttributeError, ValueError):
        return False


def _confirm(L: str, phase: str, by: str, previous: dict | None, changes: list[str], shown: int = 30) -> bool:
    """Show what is about to be approved and ask the person to type the phase name."""
    click.echo(msg(L, "approve_summary", phase=phase, by=by))
    if not previous:
        click.echo(msg(L, "approve_first"))
    elif not changes:
        click.echo(msg(L, "no_changes"))
    else:
        click.echo(msg(L, "approve_changes", date=previous.get("approved_on"), prev=previous.get("approved_by")))
        for c in changes[:shown]:
            click.echo(f"  {c.strip()}")
        if len(changes) > shown:
            click.echo(f"  … (+{len(changes) - shown})")
    answer = click.prompt(msg(L, "approve_confirm", phase=phase), default="", show_default=False)
    return answer.strip() == phase


@main.command()
@click.argument("phase", type=click.Choice(lock.PHASES))
@click.option("--by", required=True, help="Name of the person approving.")
@click.option("--record", help="Existing review record (default: a new reviews/<date>-<phase>.md).")
@click.option("--allow-open-issues", is_flag=True, help="Approve the architecture with open issues.")
@click.pass_context
def approve(ctx: click.Context, phase: str, by: str, record: str | None, allow_open_issues: bool) -> None:
    """Approve a phase and lock its contract (people only)."""
    d = _open(ctx)
    L = d.lang
    if lock.running_in_agent():
        click.echo(msg(L, "agent_refused"), err=True)
        sys.exit(3)
    if not _interactive():
        click.echo(msg(L, "approve_no_terminal"), err=True)
        sys.exit(3)
    if phase not in lock.LOCKABLE:
        click.echo(msg(L, "approve_unsupported", phase=phase), err=True)
        sys.exit(2)
    own_lock = d.rel(d.lock_path(phase))
    # Approving a phase is what clears its own drift and its own "review again" flag, and it must not be
    # blocked by the flags it raises below it (re-approving the architecture flags the schematic).
    this_and_below = {d.rel(d.lock_path(p)) for p in lock.PHASES[lock.PHASES.index(phase):]}
    findings = run_checks(d)
    errors = [
        f for f in findings
        if f.severity == "error"
        and not (f.code == "lock" and f.file == own_lock)
        and not (f.code == "upstream" and f.file in this_and_below)
    ]
    if errors:
        for f in errors:
            click.echo(f"{f.location()}  [{f.code}] {f.message}", err=True)
        click.echo(msg(L, "approve_errors"), err=True)
        sys.exit(1)
    if phase == "architecture" and not allow_open_issues:
        still_open = [i.get("id") for i in d.open_issues if i.get("decision") is None]
        if still_open:
            click.echo(msg(L, "approve_open_issues", ids=", ".join(still_open)), err=True)
            sys.exit(1)
    try:
        snap = lock.snapshot(d, phase)
    except kicad.KicadError:
        snap = None
    if phase == "schematic" and (not snap or not snap.get("components")):
        click.echo(msg(L, "approve_needs_kicad"), err=True)
        sys.exit(2)
    today = lock.today()
    previous = lock.read_lock(d, phase)
    if previous and lock.snapshot_format(previous) != lock.SNAPSHOT_FORMAT:
        # compare like with like: an old lock against the design in the old format
        try:
            changes = lock.diff(previous["snapshot"], lock.snapshot(d, phase, lock.snapshot_format(previous)))
        except kicad.KicadError:
            changes = []
    else:
        changes = lock.diff(previous["snapshot"], snap) if previous else []
    if not _confirm(L, phase, by, previous, changes):
        click.echo(msg(L, "approve_cancelled"), err=True)
        sys.exit(1)
    if not record:
        path = d.path("reviews") / f"{today}-{phase}.md"
        if not path.exists():
            body = "\n".join(f"    {c.strip()}" for c in changes) if changes else f"- {label(L, 'none')}"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(_template(_localized("review.md", L), phase=phase, date=today, by=by,
                                      phase_label=label(L, f"phase.{phase}"), changes=body), encoding="utf-8")
        record = d.rel(path)
    lock_file = lock.write_lock(d, phase, by, record, snap, today)
    fresh = Dossier(d.root)
    for p, (new, _, old) in render.stale_files(fresh).items():
        if new != old:
            p.write_text(new, encoding="utf-8")
    click.echo(msg(L, "approved", phase=phase, by=by, lock=d.rel(lock_file), record=record))
    for below, up in lock.UPSTREAM.items():
        lk_below = lock.read_lock(fresh, below)
        if up == phase and lk_below:
            status = lock.upstream_status(fresh, below, lk_below)
            if status and status[0] == "stale":
                click.echo(click.style(msg(L, "approve_downstream", phase=label(L, f"phase.{below}"), phase_id=below,
                                           up=label(L, f"phase.{phase}")), fg="yellow"))


@main.command(name="diff")
@click.argument("phase", type=click.Choice(lock.LOCKABLE), required=False)
@click.pass_context
def diff_cmd(ctx: click.Context, phase: str | None) -> None:
    """Show what changed in each approved phase since its approval."""
    d = _open(ctx)
    if not phase and not any(lock.read_lock(d, ph) for ph in lock.LOCKABLE):
        click.echo(msg(d.lang, "no_phase_approved"))
        return
    for ph in [phase] if phase else lock.LOCKABLE:
        lk = lock.read_lock(d, ph)
        if not lk:
            if phase:
                click.echo(msg(d.lang, "not_approved", phase=ph))
            continue
        click.echo(click.style(f"{ph} ({lk.get('approved_by')}, {lk.get('approved_on')})", bold=True))
        status = lock.upstream_status(d, ph, lk)
        if status:
            kind, info = status
            click.echo(click.style("  " + msg(d.lang, f"upstream_{kind}", phase=label(d.lang, f"phase.{ph}"), phase_id=ph,
                                              up=label(d.lang, f"phase.{info['up']}"), date=lk.get("approved_on"),
                                              up_on=info.get("up_on"), up_by=info.get("up_by")), fg="yellow"))
        try:
            changes = lock.diff(lk.get("snapshot") or {}, lock.snapshot(d, ph, lock.snapshot_format(lk)))
        except kicad.KicadError as exc:
            click.echo(f"  {exc}")
            continue
        click.echo("\n".join(changes) if changes else "  " + msg(d.lang, "no_changes"))


@main.command()
@click.pass_context
def status(ctx: click.Context) -> None:
    """Phases, open issues and a count of what the dossier holds."""
    d = _open(ctx)
    L = d.lang
    _, phases = render.gen_phases(d, d.root / "README.md", [])
    click.echo(phases)
    contracts = [c for b in d.blocks for c in b.get("contract") or []] + d.system
    proposed = sum(1 for c in contracts if isinstance(c, dict) and c.get("origin") == "proposed")
    click.echo(
        f"\n{len(d.requirements)} R · {len(d.blocks)} blocks · {len(contracts)} contracts ({proposed} proposed) · "
        f"{len(d.options)} options · {len(d.parts)} parts · {len(d.decisions)} decisions · {len(d.measurements)} measurements"
    )
    still_open = [i for i in d.open_issues if i.get("decision") is None]
    for i in still_open:
        click.echo(f"  {label(L, 'open')}: {i.get('id')} · {i.get('title')}")


# ---- new ----------------------------------------------------------------------
@main.group()
def new() -> None:
    """Create a decision or measurement record from the template."""


@new.command()
@click.argument("title")
@click.pass_context
def decision(ctx: click.Context, title: str) -> None:
    d = _open(ctx)
    ids = [m.meta.get("id") for m in d.decisions if isinstance(m.meta, dict) and isinstance(m.meta.get("id"), int)]
    num = max(ids, default=0) + 1
    path = d.path("decisions") / f"{num:04d}-{slugify(title)}.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(_template(_localized("decision.md", d.lang), id=num, num=f"{num:04d}", title=title,
                              date=lock.today()), encoding="utf-8")
    click.echo(msg(d.lang, "created", path=d.rel(path)))


@new.command()
@click.argument("title")
@click.option("--id", "mid", required=True, help="Measurement id from measurements_planned (M1, M2…).")
@click.option("--date", "date", default=None, help="Default: today.")
@click.pass_context
def measurement(ctx: click.Context, title: str, mid: str, date: str | None) -> None:
    d = _open(ctx)
    date = date or lock.today()
    path = d.path("measurements") / f"{date}-{slugify(title)}.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        click.echo(msg(d.lang, "skipped_exists", path=d.rel(path)))
        return
    path.write_text(_template(_localized("measurement.md", d.lang), id=mid, title=title, date=date), encoding="utf-8")
    click.echo(msg(d.lang, "created", path=d.rel(path)))


# ---- init -------------------------------------------------------------------
@main.command()
@click.argument("path", type=click.Path(file_okay=False, path_type=Path), default=".")
@click.option("--project", help="Project name (default: folder name).")
@click.option("--board", help="Board name (default: project name).")
@click.option("--lang", type=click.Choice(["en", "es"]), default="en")
@click.option("--claude", is_flag=True, help="Also write .claude/settings.json with the agent guard.")
@click.option("--ci", type=click.Choice(["github"]), help="Also write a CI workflow that runs `hwd check`.")
def init(path: Path, project: str | None, board: str | None, lang: str, claude: bool, ci: str | None) -> None:
    """Create the skeleton of a dossier (never overwrites a file)."""
    path = path.resolve()
    project = project or path.name
    board = board or slugify(project)
    es = lang == "es"
    values = {
        "project": project, "title": project, "lang": lang, "board": board,
        "req_title": "Alimentación" if es else "Supply",
        "req_value": "3,3 V desde USB" if es else "3.3 V from USB",
        "req_why": "Ejemplo: sustitúyelo" if es else "Example: replace it",
        "block_name": "Alimentación" if es else "Power",
        "derivation": "Ejemplo" if es else "Example",
    }
    files = {
        CONFIG_FILE: _template("dossier.yaml", **values),
        "architecture/requirements.yaml": _template("requirements.yaml", **values),
        "architecture/architecture.yaml": _template("architecture.yaml", **values),
        "options/options.yaml": _template("options.yaml", **values),
        "README.md": _template(_localized("README.md", lang), **values),
        "AGENTS.md": _template(_localized("AGENTS.md", lang)),
        ".gitignore": _template("gitignore.txt"),
        "decisions/README.md": _template(_localized("decisions-README.md", lang)),
        "measurements/README.md": _template(_localized("measurements-README.md", lang)),
        "parts/.gitkeep": "",
        "reviews/.gitkeep": "",
        "dfm/.gitkeep": "",
        "docs/.gitkeep": "",
        "cad/.gitkeep": "",
    }
    if claude:
        files[".claude/settings.json"] = _template("claude-settings.json")
    if ci == "github":
        files[".github/workflows/dossier.yml"] = _template("ci-github.yml", version=__version__)
    created = []
    for rel, text in files.items():
        target = path / rel
        if target.exists():
            click.echo(msg(lang, "skipped_exists", path=rel))
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
        created.append(target.resolve())
        click.echo(msg(lang, "created", path=rel))
    # Fill the generated blocks of the files just written, so that `hwd check` passes right away.
    # Files that were already there are left as they are.
    for p, (new, _, _) in render.stale_files(Dossier(path)).items():
        if p.resolve() in created:
            p.write_text(new, encoding="utf-8")
    pro = Dossier(path).cad_project
    if not (pro and pro.exists()):
        rel_pro = f"cad/{board}.kicad_pro"
        click.echo(msg(lang, "init_next_kicad", pro=rel_pro, board=board))


# ---- schema / hook ----------------------------------------------------------
@main.command()
@click.argument("kind", type=click.Choice(sorted(SCHEMAS)))
def schema(kind: str) -> None:
    """Print the JSON Schema of a dossier file."""
    click.echo(json.dumps(get_schema(kind), indent=2, ensure_ascii=False))


@main.group(name="hook")
def hook_group() -> None:
    """Agent guards."""


@hook_group.command(name="claude")
def hook_claude() -> None:
    """Claude Code PreToolUse hook: reads the tool call on stdin, denies edits to approved contracts."""
    sys.exit(hook.main_claude())


if __name__ == "__main__":
    main()
