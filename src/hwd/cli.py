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

from . import __version__, dfm, hook, kicad, lock, render, sheets, sign
from .check import run_checks
from .i18n import label, msg
from .model import CONFIG_FILE, Dossier, parse_yaml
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


def _summary(L: str, previous: dict | None, changes: list[str], shown: int = 30) -> None:
    """What changed since the phase was last approved (or that it never was)."""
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


def _confirm(L: str, phase: str, by: str, previous: dict | None, changes: list[str]) -> bool:
    """Show what is about to be approved and ask the person to type the phase name."""
    click.echo(msg(L, "approve_summary", phase=phase, by=by))
    _summary(L, previous, changes)
    answer = click.prompt(msg(L, "approve_confirm", phase=phase), default="", show_default=False)
    return answer.strip() == phase


def _person_at_terminal(L: str, cmd: str) -> None:
    """Approving and signing are for people: refuse inside an AI agent or without a terminal."""
    if lock.running_in_agent():
        click.echo(msg(L, "agent_refused_cmd", cmd=cmd), err=True)
        sys.exit(3)
    if not _interactive():
        click.echo(msg(L, "no_terminal", cmd=cmd), err=True)
        sys.exit(3)


def _my_key(L: str) -> tuple[Path, str, str]:
    """(private key, public key line, fingerprint) of the person at this machine, ready to sign."""
    key = sign.signing_key()
    if not key:
        click.echo(msg(L, "no_signing_key"), err=True)
        sys.exit(2)
    try:
        pub = sign.public_key(key)
        fp = sign.fingerprint(pub)
        protected = sign.has_passphrase(key)
    except sign.SignError as exc:
        click.echo(msg(L, "key_error", file=key, err=str(exc)), err=True)
        sys.exit(2)
    if not protected:
        click.echo(msg(L, "key_no_passphrase", file=key), err=True)
        sys.exit(2)
    return key, pub, fp


def _me(d: Dossier, L: str) -> tuple[dict, Path, str]:
    """(person in people.yaml, private key, fingerprint) of the person at this machine."""
    key, _, fp = _my_key(L)
    people = d.yaml("people")
    p, _ = sign.find_key(people.data, fp)
    if not p:
        click.echo(msg(L, "not_in_people", fp=fp, people=people.rel), err=True)
        sys.exit(2)
    return p, key, fp


def _sign(L: str, statement: dict, key: Path) -> str:
    try:
        return sign.sign(statement, key)
    except sign.SignError as exc:
        click.echo(msg(L, "sign_failed", err=str(exc)), err=True)
        sys.exit(1)


def _blocking_errors(d: Dossier, phase: str) -> list:
    """Errors that stop approving or signing `phase`. Not the ones that approving it is meant to settle: its
    own drift and signatures, and the "review again" flags on it and below (re-approving the architecture
    flags the schematic)."""
    own_lock = d.rel(d.lock_path(phase))
    this_and_below = {d.rel(d.lock_path(p)) for p in lock.PHASES[lock.PHASES.index(phase):]}
    return [
        f for f in run_checks(d)
        if f.severity == "error"
        and not (f.code in ("lock", "signature") and f.file == own_lock)
        and not (f.code == "upstream" and f.file in this_and_below)
    ]


def _snapshot_and_changes(d: Dossier, L: str, phase: str) -> tuple[dict | None, dict | None, list[str]]:
    try:
        snap = lock.snapshot(d, phase)
    except kicad.KicadError:
        snap = None
    if phase == "schematic" and (not snap or not snap.get("components")):
        click.echo(msg(L, "approve_needs_kicad"), err=True)
        sys.exit(2)
    previous = lock.read_lock(d, phase)
    if previous and lock.snapshot_format(previous) != lock.SNAPSHOT_FORMAT:
        # compare like with like: an old lock against the design in the old format
        try:
            changes = lock.diff(previous["snapshot"], lock.snapshot(d, phase, lock.snapshot_format(previous)))
        except kicad.KicadError:
            changes = []
    else:
        changes = lock.diff(previous["snapshot"], snap) if previous else []
    return snap, previous, changes


def _author_signatures(d: Dossier, phase: str, digest: str) -> list[dict]:
    """Valid author signatures of exactly this design of the phase."""
    path = d.authors_path(phase)
    if not path.exists():
        return []
    data = parse_yaml(path.read_text(encoding="utf-8")) or {}
    people = d.yaml("people").data
    out = []
    for e in data.get("signatures") or []:
        if not isinstance(e, dict) or not isinstance(e.get("signed"), dict):
            continue
        st = e["signed"]
        if (e.get("role") == "author" and st.get("kind") == sign.AUTHOR_KIND and st.get("phase") == phase
                and st.get("sha256") == digest and st.get("project") == d.config.get("project")
                and sign.check_entry(people, e) is None):
            out.append(e)
    return out


@main.command()
@click.argument("phase", type=click.Choice(lock.PHASES))
@click.option("--by", help="Name of the person approving. With signatures (people.yaml), it is who your key says.")
@click.option("--record", help="Existing review record (default: a new reviews/<date>-<phase>.md).")
@click.option("--allow-open-issues", is_flag=True, help="Approve the architecture with open issues.")
@click.pass_context
def approve(ctx: click.Context, phase: str, by: str | None, record: str | None, allow_open_issues: bool) -> None:
    """Approve a phase and lock its contract (people only). With signatures, as its reviewer."""
    d = _open(ctx)
    L = d.lang
    _person_at_terminal(L, "approve")
    if phase not in lock.LOCKABLE:
        click.echo(msg(L, "approve_unsupported", phase=phase), err=True)
        sys.exit(2)
    signed = d.yaml("people").exists
    if signed:
        me, key, fp = _me(d, L)
        if by and by != me.get("id"):
            click.echo(msg(L, "approve_by_mismatch", by=by, me=me.get("id")), err=True)
            sys.exit(2)
        by = me["id"]
    elif not by:
        click.echo(msg(L, "approve_needs_by"), err=True)
        sys.exit(2)
    errors = _blocking_errors(d, phase)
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
    snap, previous, changes = _snapshot_and_changes(d, L, phase)
    today = lock.today()

    def write_record() -> str:
        path = d.path("reviews") / f"{today}-{phase}.md"
        if not path.exists():
            body = "\n".join(f"    {c.strip()}" for c in changes) if changes else f"- {label(L, 'none')}"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(_template(_localized("review.md", L), phase=phase, date=today, by=by,
                                      phase_label=label(L, f"phase.{phase}"), changes=body), encoding="utf-8")
        return d.rel(path)

    signatures = None
    if signed:
        digest = lock.digest(snap)
        authors = _author_signatures(d, phase, digest)
        if not authors:
            click.echo(msg(L, "approve_no_author", phase=phase), err=True)
            sys.exit(1)
        author_ids = sorted({a["by"] for a in authors})
        if by in author_ids and not sign.self_review_allowed(d.yaml("people").data):
            click.echo(msg(L, "approve_self_review", by=by), err=True)
            sys.exit(1)
        if not record:
            path = d.path("reviews") / f"{today}-{phase}.md"
            if not path.exists():
                # what the reviewer signs is their review: write it first, sign it after
                rel = write_record()
                click.echo(msg(L, "approve_write_record", record=rel, phase=phase))
                sys.exit(1)
            record = d.rel(path)
        record_path = d.root / record
        if not record_path.exists():
            click.echo(msg(L, "missing_file", what="review record", path=record), err=True)
            sys.exit(2)
        click.echo(msg(L, "approve_summary_signed", phase=phase, by=by, authors=", ".join(author_ids)))
        _summary(L, previous, changes)
        click.echo(msg(L, "approve_sign_now", record=record, fp=fp))
        statement = {"kind": sign.REVIEW_KIND, "project": d.config.get("project"), "phase": phase, "sha256": digest,
                     "record": record, "record_sha256": sign.file_sha256(record_path), "authors": author_ids,
                     "by": by, "date": today}
        signature = _sign(L, statement, key)
        signatures = [*authors, sign.entry("reviewer", by, today, fp, statement, signature)]
    else:
        if not _confirm(L, phase, by, previous, changes):
            click.echo(msg(L, "approve_cancelled"), err=True)
            sys.exit(1)
        record = record or write_record()
    lock_file = lock.write_lock(d, phase, by, record, snap, today, signatures=signatures)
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


# ---- signatures: hwd sign, hwd people, hwd key, hwd whoami ----------------------------
AUTHORS_HEADER = "# Author signatures written by `hwd sign`. Do not edit: `hwd approve` and `hwd check` verify them.\n"
PEOPLE_HEADER = ("# People who may sign in this dossier, and its owners. Written by `hwd people`; after editing it\n"
                 "# by hand, an owner signs it again with `hwd people sign`.\n")


@main.command(name="sign")
@click.argument("phase", type=click.Choice(lock.LOCKABLE))
@click.pass_context
def sign_cmd(ctx: click.Context, phase: str) -> None:
    """Sign a phase as its author: this design is mine and ready for review (people only)."""
    d = _open(ctx)
    L = d.lang
    _person_at_terminal(L, "sign")
    if not d.yaml("people").exists:
        click.echo(msg(L, "sign_needs_people", people=d.yaml("people").rel), err=True)
        sys.exit(2)
    me, key, fp = _me(d, L)
    errors = _blocking_errors(d, phase)
    if errors:
        for f in errors:
            click.echo(f"{f.location()}  [{f.code}] {f.message}", err=True)
        click.echo(msg(L, "sign_errors"), err=True)
        sys.exit(1)
    snap, previous, changes = _snapshot_and_changes(d, L, phase)
    today = lock.today()
    digest = lock.digest(snap)
    click.echo(msg(L, "sign_summary", phase=phase, by=me["id"]))
    _summary(L, previous, changes)
    click.echo(msg(L, "sign_now", fp=fp))
    statement = {"kind": sign.AUTHOR_KIND, "project": d.config.get("project"), "phase": phase, "sha256": digest,
                 "by": me["id"], "date": today}
    signature = _sign(L, statement, key)
    path = d.authors_path(phase)
    data = (parse_yaml(path.read_text(encoding="utf-8")) if path.exists() else None) or {}
    kept = [e for e in data.get("signatures") or []
            if not (isinstance(e, dict) and e.get("by") == me["id"] and (e.get("signed") or {}).get("sha256") == digest)]
    kept.append(sign.entry("author", me["id"], today, fp, statement, signature))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(AUTHORS_HEADER + sign.dump({"phase": phase, "signatures": kept}), encoding="utf-8")
    click.echo(msg(L, "signed_author", phase=phase, by=me["id"], file=d.rel(path)))


def _write_people(d: Dossier, data: dict, by: str, fp: str, key: Path) -> Path:
    today = lock.today()
    content = sign.people_content(data)
    statement = {**sign.people_statement(d.config.get("project"), content), "by": by, "date": today}
    signature = _sign(d.lang, statement, key)
    out = {**content, "signature": sign.entry("owner", by, today, fp, statement, signature)}
    path = d.path("people")
    path.write_text(PEOPLE_HEADER + sign.dump(out), encoding="utf-8")
    return path


@main.group()
def people() -> None:
    """Who may sign in this dossier, and its owners (people.yaml)."""


@people.command(name="init")
@click.option("--id", "pid", required=True, help="Your short name in this dossier, e.g. mau.")
@click.option("--name", required=True, help="Your name, as people know you.")
@click.option("--contact", help="Optional contact.")
@click.option("--no-self-review", is_flag=True, help="A reviewer must not be an author of what they approve.")
@click.pass_context
def people_init(ctx: click.Context, pid: str, name: str, contact: str | None, no_self_review: bool) -> None:
    """Set up signatures: you become the first person and owner of this dossier."""
    d = _open(ctx)
    L = d.lang
    _person_at_terminal(L, "people init")
    if d.yaml("people").exists:
        click.echo(msg(L, "people_exists", people=d.yaml("people").rel), err=True)
        sys.exit(2)
    if not re.fullmatch(r"[a-z0-9][a-z0-9._/-]*", pid):
        click.echo(msg(L, "bad_person_id", id=pid), err=True)
        sys.exit(2)
    key, pub, fp = _my_key(L)
    entry = {"id": pid, "name": name}
    if contact:
        entry["contact"] = contact
    entry["keys"] = [{"key": pub, "since": lock.today()}]
    data = {"dossier": str(d.config.get("dossier") or "0.1"), "kind": "people", "owners": [pid], "policy": {"self_review": not no_self_review},
            "people": [entry]}
    click.echo(msg(L, "sign_now", fp=fp))
    path = _write_people(d, data, pid, fp, key)
    click.echo(msg(L, "people_created", people=d.rel(path), id=pid, fp=fp))


@people.command(name="add")
@click.option("--id", "pid", required=True, help="Their short name in this dossier.")
@click.option("--name", required=True, help="Their name, as people know them.")
@click.option("--key", "pubkey", required=True, help="Their public key: the line `hwd key show` prints, or its .pub file.")
@click.option("--contact", help="Optional contact.")
@click.option("--owner", "as_owner", is_flag=True, help="Make them an owner too.")
@click.pass_context
def people_add(ctx: click.Context, pid: str, name: str, pubkey: str, contact: str | None, as_owner: bool) -> None:
    """Add a person who may sign, and sign people.yaml again (owners only)."""
    d = _open(ctx)
    L = d.lang
    _person_at_terminal(L, "people add")
    doc = d.yaml("people")
    if not doc.exists or doc.error or not isinstance(doc.data, dict):
        click.echo(msg(L, "sign_needs_people", people=doc.rel), err=True)
        sys.exit(2)
    if not re.fullmatch(r"[a-z0-9][a-z0-9._/-]*", pid):
        click.echo(msg(L, "bad_person_id", id=pid), err=True)
        sys.exit(2)
    if sign.person(doc.data, pid):
        click.echo(msg(L, "person_exists", id=pid), err=True)
        sys.exit(2)
    line = pubkey.strip()
    if not line.startswith(("ssh-", "ecdsa-", "sk-")):  # a .pub file
        try:
            line = Path(pubkey).expanduser().read_text(encoding="utf-8").strip()
        except OSError as exc:
            click.echo(msg(L, "key_error", file=pubkey, err=str(exc)), err=True)
            sys.exit(2)
    try:
        kind, blob = sign.split_key(line)
    except sign.SignError as exc:
        click.echo(msg(L, "key_error", file=pubkey, err=str(exc)), err=True)
        sys.exit(2)
    other, _ = sign.find_key(doc.data, sign.fingerprint(line))
    if other:
        click.echo(msg(L, "key_in_use", id=other.get("id")), err=True)
        sys.exit(2)
    key, _, fp = _my_key(L)
    me, _ = sign.find_key(doc.data, fp)
    if not me or me.get("id") not in sign.owners(doc.data):
        click.echo(msg(L, "people_not_owner_me", fp=fp), err=True)
        sys.exit(2)
    data = sign.people_content(doc.data)
    entry = {"id": pid, "name": name}
    if contact:
        entry["contact"] = contact
    entry["keys"] = [{"key": f"{kind} {blob}", "since": lock.today()}]
    data["people"] = [*sign.persons(data), entry]
    if as_owner:
        data["owners"] = [*sign.owners(data), pid]
    click.echo(msg(L, "sign_now", fp=fp))
    path = _write_people(d, data, me["id"], fp, key)
    click.echo(msg(L, "people_added", id=pid, people=d.rel(path), by=me["id"]))


@people.command(name="sign")
@click.pass_context
def people_sign(ctx: click.Context) -> None:
    """Sign people.yaml again after editing it (owners only)."""
    d = _open(ctx)
    L = d.lang
    _person_at_terminal(L, "people sign")
    doc = d.yaml("people")
    if not doc.exists or doc.error or not isinstance(doc.data, dict):
        click.echo(msg(L, "sign_needs_people", people=doc.rel), err=True)
        sys.exit(2)
    key, _, fp = _my_key(L)
    p, _ = sign.find_key(doc.data, fp)
    if not p or p.get("id") not in sign.owners(doc.data):
        click.echo(msg(L, "people_not_owner_me", fp=fp), err=True)
        sys.exit(2)
    click.echo(msg(L, "sign_now", fp=fp))
    path = _write_people(d, doc.data, p["id"], fp, key)
    click.echo(msg(L, "people_signed", people=d.rel(path), id=p["id"]))


@main.group()
def key() -> None:
    """Your signing key on this machine."""


@key.command(name="new")
@click.option("--path", "path", type=click.Path(path_type=Path), default=str(sign.DEFAULT_KEY), show_default=True)
def key_new(path: Path) -> None:
    """Create a signing key (ssh-keygen asks for its passphrase) and use it."""
    L = "en"
    _person_at_terminal(L, "key new")
    path = path.expanduser()
    if path.exists():
        click.echo(msg(L, "key_exists", file=path), err=True)
        sys.exit(2)
    try:
        sign.new_key(path, "hwd signing key")
        protected = sign.has_passphrase(path)
    except sign.SignError as exc:
        click.echo(msg(L, "key_error", file=path, err=str(exc)), err=True)
        sys.exit(1)
    if not protected:
        click.echo(msg(L, "key_no_passphrase", file=path), err=True)
        sys.exit(1)
    cfg = sign.load_config() | {"signing_key": str(path)}
    sign.save_config(cfg)
    click.echo(msg(L, "key_ready", file=path, fp=sign.fingerprint(sign.public_key(path))))


@key.command(name="use")
@click.argument("path", type=click.Path(path_type=Path))
def key_use(path: Path) -> None:
    """Sign with an existing key (it must have a passphrase)."""
    L = "en"
    _person_at_terminal(L, "key use")
    path = path.expanduser().resolve()
    try:
        fp = sign.fingerprint(sign.public_key(path))
        protected = sign.has_passphrase(path)
    except sign.SignError as exc:
        click.echo(msg(L, "key_error", file=path, err=str(exc)), err=True)
        sys.exit(2)
    if not protected:
        click.echo(msg(L, "key_no_passphrase", file=path), err=True)
        sys.exit(2)
    sign.save_config(sign.load_config() | {"signing_key": str(path)})
    click.echo(msg(L, "key_ready", file=path, fp=fp))


@key.command(name="show")
def key_show() -> None:
    """Print your public key, to send to an owner of a dossier."""
    key = sign.signing_key()
    if not key:
        click.echo(msg("en", "no_signing_key"), err=True)
        sys.exit(2)
    try:
        click.echo(sign.public_key(key))
    except sign.SignError as exc:
        click.echo(msg("en", "key_error", file=key, err=str(exc)), err=True)
        sys.exit(2)


@key.command(name="trust")
@click.argument("fingerprint")
def key_trust(fingerprint: str) -> None:
    """Trust an owner's key on this machine (check the fingerprint with them first)."""
    L = "en"
    _person_at_terminal(L, "key trust")
    if not re.fullmatch(r"SHA256:[A-Za-z0-9+/]{43}", fingerprint):
        click.echo(msg(L, "bad_fingerprint", fp=fingerprint), err=True)
        sys.exit(2)
    cfg = sign.load_config()
    keys = [k for k in cfg.get("trusted_keys") or [] if k != fingerprint]
    sign.save_config(cfg | {"trusted_keys": [*keys, fingerprint]})
    click.echo(msg(L, "key_trusted", fp=fingerprint))


@main.command()
@click.pass_context
def whoami(ctx: click.Context) -> None:
    """Your signing key, and who you are in this dossier."""
    d = Dossier.open(ctx.obj["start"])
    L = d.lang if d else "en"
    key = sign.signing_key()
    fp = None
    if not key:
        click.echo(msg(L, "no_signing_key"))
    else:
        try:
            fp = sign.fingerprint(sign.public_key(key))
            protected = sign.has_passphrase(key)
        except sign.SignError as exc:
            click.echo(msg(L, "key_error", file=key, err=str(exc)))
        else:
            click.echo(msg(L, "whoami_key", file=key, fp=fp, protected=label(L, "yes" if protected else "no")))
    if not d:
        return
    people_doc = d.yaml("people")
    if not people_doc.exists:
        click.echo(msg(L, "whoami_no_people", people=people_doc.rel))
        return
    p, _ = sign.find_key(people_doc.data, fp) if fp else (None, None)
    if p:
        role = label(L, "owner") if p.get("id") in sign.owners(people_doc.data) else label(L, "person")
        click.echo(msg(L, "whoami_person", id=p.get("id"), name=p.get("name"), role=role))
    else:
        click.echo(msg(L, "whoami_not_listed", people=people_doc.rel))
    trusted = sorted(sign.pinned_keys())
    click.echo(msg(L, "whoami_trusted", keys=", ".join(trusted) if trusted else label(L, "none")))


@main.command(name="sheets")
@click.option("--dry-run", is_flag=True, help="Show what would change, and write nothing.")
@click.pass_context
def sheets_cmd(ctx: click.Context, dry_run: bool) -> None:
    """Draw the architecture's block diagram in the root sheet of the KiCad schematic (adds what is missing)."""
    d = _open(ctx)
    L = d.lang
    try:
        p = sheets.plan(d)
    except sheets.SheetsError as exc:
        if str(exc) == "no_root":
            click.echo(msg(L, "sheets_no_project"), err=True)
        else:
            click.echo(msg(L, "sheets_unreadable", err=str(exc)), err=True)
        sys.exit(2)
    busy = sheets.locked(list(p.writes))
    if busy and not dry_run:
        click.echo(msg(L, "sheets_open_in_kicad", files=", ".join(d.rel(f) for f in busy)), err=True)
        sys.exit(1)
    root = d.rel(p.root)
    for name in p.added_sheets:
        click.echo(msg(L, "sheets_added", sheet=name, root=root))
    for sheet, pin in p.added_pins:
        click.echo(msg(L, "sheets_pin_added", sheet=sheet, pin=pin))
    for f in p.created:
        click.echo(msg(L, "sheets_file_created", file=d.rel(f)))
    for f, name in p.child_labels:
        click.echo(msg(L, "sheets_label_added", file=d.rel(f), label=name))
    for name in p.extra_sheets:
        click.echo(msg(L, "sheets_extra_sheet", sheet=name))
    for sheet, pin in p.extra_pins:
        click.echo(msg(L, "sheets_extra_pin", sheet=sheet, pin=pin))
    for sheet, have, want in p.other_file:
        click.echo(msg(L, "sheets_other_file", sheet=sheet, have=have, want=want))
    if p.skipped:
        click.echo(msg(L, "sheets_skipped", refs=", ".join(p.skipped)))
    for names in p.conflicts:
        click.echo(msg(L, "sheets_conflict", names=", ".join(names), used=names[0]))
    if not p.changes:
        click.echo(msg(L, "sheets_nothing"))
        return
    if dry_run:
        click.echo(msg(L, "sheets_dry_run"))
        return
    sheets.apply(p)
    click.echo(msg(L, "sheets_done", root=root))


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
