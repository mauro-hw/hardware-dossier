"""Generated blocks inside hand-written Markdown.

    <!-- hwd:begin requirements -->
    (hwd writes here)
    <!-- hwd:end -->

The text outside the marks belongs to people; the text inside belongs to hwd.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Callable

from . import dfm, lock
from .i18n import label
from .model import Dossier, MdDoc

BEGIN = re.compile(r"<!-- hwd:begin (?P<spec>[^>]*?) -->[ \t]*\n")
END = "<!-- hwd:end -->"


class RenderError(Exception):
    pass


# ---- helpers ----------------------------------------------------------------
def fmt(v: Any, lang: str) -> str:
    if v is None:
        return ""
    if isinstance(v, bool):
        return str(v).lower()
    if isinstance(v, (int, float)):
        s = str(v)
        if lang == "es":
            s = s.replace(".", ",")
        return s.replace("-", "−") if s.startswith("-") else s
    if isinstance(v, list):
        return ", ".join(fmt(i, lang) for i in v)
    return str(v)


def cell(v: Any, lang: str = "en") -> str:
    return " ".join(fmt(v, lang).split()).replace("|", "\\|")


def table(headers: list[str], rows: list[list[Any]], lang: str) -> str:
    out = ["| " + " | ".join(headers) + " |", "|" + "---|" * len(headers)]
    out += ["| " + " | ".join(cell(c, lang) for c in row) + " |" for row in rows]
    return "\n".join(out)


def link(d: Dossier, here: Path, target: Path, text: str) -> str:
    rel = Path(_relpath(target, here.parent))
    return f"[{text}]({rel.as_posix()})"


def _relpath(target: Path, start: Path) -> str:
    import os

    return os.path.relpath(target, start)


# ---- generators -------------------------------------------------------------
def gen_requirements(d: Dossier, here: Path, args: list[str]) -> tuple[str, str]:
    L = d.lang
    rows = []
    for r in d.requirements:
        why = r.get("why") or ""
        links = [link(d, here, d.root / ref.split("#")[0], Path(ref.split("#")[0]).name)
                 for ref in r.get("refs") or [] if (d.root / ref.split("#")[0]).exists()]
        if links:
            why = f"{why} ({', '.join(links)})" if why else ", ".join(links)
        rows.append([r.get("id"), r.get("title"), r.get("value"), why])
    head = [label(L, "num"), label(L, "requirement"), label(L, "target"), label(L, "why")]
    return d.rel(d.path("requirements")), table(head, rows, L)


def _contract_rows(items: list[dict], L: str) -> list[list[Any]]:
    rows = []
    for c in items:
        if not isinstance(c, dict):
            continue
        value = c.get("typ") if "typ" in c else c.get("value")
        if "items" in c:
            value = "; ".join(c["items"])
        tol = c.get("tolerance")
        if tol is not None and value is not None:
            value = f"{fmt(value, L)} ± {fmt(tol, L)}"
        if c.get("settings"):
            value = f"{fmt(value, L)} ({fmt(c['settings'], L)})" if value is not None else fmt(c["settings"], L)
            if tol is not None and "typ" not in c and "value" not in c:
                value = f"{value} ± {fmt(tol, L)}"
        rows.append([
            f"`{c.get('param')}`", c.get("min"), value, c.get("max"), c.get("unit"),
            c.get("conditions"), label(L, f"origin.{c.get('origin')}"),
        ])
    return rows


def gen_contracts(d: Dossier, here: Path, args: list[str]) -> tuple[str, str]:
    L = d.lang
    head = [label(L, h) for h in ("parameter", "min", "typ", "max", "unit", "conditions", "origin")]
    wanted = set(args)
    parts = []
    if not wanted and d.board_ports:
        rows = []
        for p in d.board_ports:
            for r in _contract_rows(p.get("contract") or [], L):
                rows.append([f"`{p.get('id')}` · {r[0]}", *r[1:]])
        if rows:
            parts.append(f"**{label(L, 'board_ports')}**\n\n" + table(head, rows, L))
    for b in d.blocks:
        if wanted and b.get("id") not in wanted:
            continue
        title = f"**{b.get('name')}** (`{b.get('id')}`"
        if b.get("instances"):
            title += f", {label(L, 'instances')}: {', '.join(b['instances'])}"
        title += ")"
        if b.get("requirements"):
            title += " · " + ", ".join(b["requirements"])
        parts.append(title + "\n\n" + table(head, _contract_rows(b.get("contract") or [], L), L))
    if (not wanted or "system" in wanted) and d.system:
        parts.append(f"**{label(L, 'system')}**\n\n" + table(head, _contract_rows(d.system, L), L))
    if wanted - {b.get("id") for b in d.blocks} - {"system"}:
        raise RenderError(f"unknown block(s): {', '.join(sorted(wanted - {b.get('id') for b in d.blocks} - {'system'}))}")
    return d.rel(d.path("architecture")), "\n\n".join(parts)


def gen_options(d: Dossier, here: Path, args: list[str]) -> tuple[str, str]:
    L = d.lang
    rows = []
    for o in d.options:
        used = ", ".join(f"{u.get('release')}: {u.get('setting')}" for u in o.get("used") or []) or label(L, "never")
        req = o.get("requirement")
        rows.append([
            o.get("id"), o.get("title"), ", ".join(req) if isinstance(req, list) else req,
            o.get("default"), "; ".join(o.get("alternatives") or []), label(L, f"state.{o.get('state')}"), used,
        ])
    head = [label(L, h) for h in ("id", "option", "req_short", "default", "alternatives", "state", "used")]
    return d.rel(d.path("options")), table(head, rows, L)


def gen_parts(d: Dossier, here: Path, args: list[str]) -> tuple[str, str]:
    L = d.lang
    rows = []
    for stem, doc in d.parts.items():
        data = doc.data if isinstance(doc.data, dict) else {}
        part, ds, lc = data.get("part") or {}, data.get("datasheet") or {}, data.get("lifecycle") or {}
        name = link(d, here, doc.path, part.get("mpn", stem))
        sheet = f"[rev. {ds.get('revision')}]({ds.get('url')})" if ds.get("url") else ""
        rows.append([name, part.get("manufacturer"), sheet, label(L, f"lifecycle.{lc.get('status')}"), lc.get("checked")])
    head = [label(L, h) for h in ("part", "manufacturer", "datasheet", "lifecycle", "checked")]
    return d.rel(d.path("parts")) + "/", table(head, rows, L)


def _part(d: Dossier, args: list[str]) -> tuple[str, dict]:
    if not args or args[0] not in d.parts:
        raise RenderError(f"unknown part '{args[0] if args else ''}'")
    doc = d.parts[args[0]]
    return doc.rel, doc.data if isinstance(doc.data, dict) else {}


def gen_part_values(d: Dossier, here: Path, args: list[str]) -> tuple[str, str]:
    L = d.lang
    src, data = _part(d, args)
    values = [v for v in data.get("values") or [] if isinstance(v, dict)]
    if len(args) > 1:
        order = args[1].split(",")
        by_id = {v.get("id"): v for v in values}
        missing = [i for i in order if i not in by_id]
        if missing:
            raise RenderError(f"unknown value(s): {', '.join(missing)}")
        values = [by_id[i] for i in order]
    rows = []
    for v in values:
        param = v.get("parameter")
        if not v.get("verified"):
            param = f"{param} {label(L, 'to_verify')}"
        rows.append([param, v.get("min"), v.get("typ"), v.get("max"), v.get("unit"), v.get("conditions"), v.get("page")])
    head = [label(L, h) for h in ("parameter", "min", "typ", "max", "unit", "conditions", "page")]
    return src, table(head, rows, L)


def gen_part_pinout(d: Dossier, here: Path, args: list[str]) -> tuple[str, str]:
    L = d.lang
    src, data = _part(d, args)
    pins = (data.get("pinout") or {}).get("pins") or {}
    rows = [[k, (p or {}).get("name"), (p or {}).get("note")] for k, p in pins.items()]
    return src, table([label(L, "pin"), label(L, "signal"), label(L, "note")], rows, L)


def _sorted_records(docs: list[MdDoc], key: str) -> list[MdDoc]:
    return sorted((m for m in docs if isinstance(m.meta, dict)), key=lambda m: str(m.meta.get(key)))


def gen_decisions(d: Dossier, here: Path, args: list[str]) -> tuple[str, str]:
    L = d.lang
    rows = []
    for m in sorted((m for m in d.decisions if isinstance(m.meta, dict)), key=lambda m: m.meta.get("id") or 0):
        meta = m.meta
        rows.append([f"{meta.get('id'):04d}" if isinstance(meta.get("id"), int) else meta.get("id"),
                     link(d, here, m.path, meta.get("title", m.path.stem)),
                     label(L, f"decision.{meta.get('status')}"), meta.get("date")])
    head = [label(L, h) for h in ("num", "decision", "status", "date")]
    return d.rel(d.path("decisions")) + "/", table(head, rows, L)


def gen_measurements(d: Dossier, here: Path, args: list[str]) -> tuple[str, str]:
    L = d.lang
    done: dict[str, list[MdDoc]] = {}
    for m in _sorted_records(d.measurements, "date"):
        done.setdefault(m.meta.get("id"), []).append(m)
    rows = []
    planned_ids = []
    for p in d.measurements_planned:
        planned_ids.append(p.get("id"))
        status = ", ".join(
            link(d, here, m.path, f"{m.meta.get('date')}: {label(L, 'result.' + str(m.meta.get('result')))}")
            for m in done.get(p.get("id"), [])
        ) or label(L, "planned")
        rows.append([p.get("id"), p.get("what"), ", ".join(p.get("closes") or []), status])
    for mid, records in done.items():
        if mid in planned_ids:
            continue
        for m in records:
            rows.append([mid, link(d, here, m.path, m.meta.get("title", "")), ", ".join(m.meta.get("closes") or []),
                         label(L, "result." + str(m.meta.get("result")))])
    head = [label(L, h) for h in ("id", "what", "closes", "status")]
    return d.rel(d.path("architecture")) + " + " + d.rel(d.path("measurements")) + "/", table(head, rows, L)


def gen_open_issues(d: Dossier, here: Path, args: list[str]) -> tuple[str, str]:
    L = d.lang
    by_id = {m.meta.get("id"): m for m in d.decisions if isinstance(m.meta, dict)}
    rows = []
    for i in d.open_issues:
        dec = i.get("decision")
        if dec is None:
            state = label(L, "open")
        elif dec in by_id:
            state = link(d, here, by_id[dec].path, f"{dec:04d}")
        else:
            state = str(dec)
        rows.append([i.get("id"), i.get("title"), ", ".join(i.get("blocks") or []), state])
    head = [label(L, h) for h in ("id", "issue", "affects", "decision")]
    return d.rel(d.path("architecture")), table(head, rows, L)


def gen_phases(d: Dossier, here: Path, args: list[str]) -> tuple[str, str]:
    L = d.lang
    rows = []
    for phase in lock.PHASES:
        lk = lock.read_lock(d, phase)
        if not lk:
            rows.append([label(L, f"phase.{phase}"), label(L, "phase_state.none"), "", ""])
            continue
        record = lk.get("record")
        when = link(d, here, d.root / record, lk.get("approved_on")) if record and (d.root / record).exists() else lk.get("approved_on")
        status = lock.upstream_status(d, phase, lk)
        if status and status[0] == "stale":
            state = label(L, "phase_state.review", up=label(L, f"phase.{status[1]['up']}"))
        else:
            state = label(L, "phase_state.approved")
        rows.append([label(L, f"phase.{phase}"), state, lk.get("approved_by"), when])
    head = [label(L, h) for h in ("phase", "status", "approved_by", "date")]
    return d.rel(d.path("reviews")) + "/", table(head, rows, L)


def gen_dfm_rules(d: Dossier, here: Path, args: list[str]) -> tuple[str, str]:
    L = d.lang
    doc = d.fab_profile
    if not isinstance(doc.data, dict):
        raise RenderError(f"no fab profile at {doc.rel}")
    fab = doc.data.get("fab") or {}
    head = [label(L, h) for h in ("rule", "fab", "project", "kicad_constraint")]
    intro = f"{fab.get('name', '')} · {fab.get('process', '')}"
    if fab.get("url"):
        intro += f" · [{fab['url']}]({fab['url']}) ({fab.get('retrieved', '')})"
    return doc.rel, intro + "\n\n" + table(head, dfm.table_rows(doc.data, L), L)


GENERATORS: dict[str, Callable[[Dossier, Path, list[str]], tuple[str, str]]] = {
    "requirements": gen_requirements,
    "contracts": gen_contracts,
    "options": gen_options,
    "parts": gen_parts,
    "part-values": gen_part_values,
    "part-pinout": gen_part_pinout,
    "decisions": gen_decisions,
    "measurements": gen_measurements,
    "open-issues": gen_open_issues,
    "phases": gen_phases,
    "dfm-rules": gen_dfm_rules,
}


# ---- engine -----------------------------------------------------------------
def blocks_in(text: str) -> list[tuple[str, int, int, int]]:
    """(spec, start of body, end of body, line of the begin mark) for every generated block."""
    out = []
    pos = 0
    while True:
        m = BEGIN.search(text, pos)
        if not m:
            return out
        end = text.find(END, m.end())
        line = text.count("\n", 0, m.start()) + 1
        if end < 0:
            out.append((m.group("spec").strip(), m.end(), -1, line))
            return out
        out.append((m.group("spec").strip(), m.end(), end, line))
        pos = end + len(END)


def render_block(d: Dossier, here: Path, spec: str) -> str:
    name, *args = spec.split()
    gen = GENERATORS.get(name)
    if not gen:
        raise RenderError("unknown generator")
    source, body = gen(d, here, args)
    note = label(d.lang, "generated_note", src=source)
    return f"<!-- {note} -->\n{body}\n"


def render_text(d: Dossier, here: Path, text: str) -> tuple[str, list[tuple[str, int, str]]]:
    """New text and a list of (spec, line, error) for blocks that could not be rendered."""
    errors = []
    out, last = [], 0
    for spec, start, end, line in blocks_in(text):
        if end < 0:
            errors.append((spec, line, "unclosed"))
            break
        try:
            body = render_block(d, here, spec)
        except RenderError as exc:
            errors.append((spec, line, str(exc)))
            body = text[start:end]
        out.append(text[last:start])
        out.append(body)
        last = end
    out.append(text[last:])
    return "".join(out), errors


def stale_files(d: Dossier) -> dict[Path, tuple[str, list]]:
    """Markdown files whose generated blocks differ from what hwd would write now."""
    changed = {}
    for path in d.markdown_files():
        text = path.read_text(encoding="utf-8")
        if "hwd:begin" not in text:
            continue
        new, errors = render_text(d, path, text)
        if new != text or errors:
            changed[path] = (new, errors, text)
    return changed


def dfm_state(d: Dossier) -> tuple[Path, str | None, str | None]:
    """(target, expected text or None if there is no profile, current text or None)."""
    target = dfm.target_path(d)
    current = target.read_text(encoding="utf-8") if target.exists() else None
    doc = d.fab_profile
    if not doc.exists or not isinstance(doc.data, dict) or doc.error:
        return target, None, current
    expected = dfm.generate(doc.data, doc.path.read_bytes(), doc.rel)
    return target, expected, current
