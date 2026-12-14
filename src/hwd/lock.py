"""Phase locks: what an approval freezes, how it is stored and how changes are shown.

A lock stores a *snapshot* of the contract of a phase (not the drawing) and its sha256.
`hwd check` recomputes the snapshot and reports a semantic diff if it moved.
"""

from __future__ import annotations

import datetime as dt
import json
import os
from pathlib import Path
from typing import Any

import yaml

from . import __version__, kicad
from .model import Dossier, sha256_bytes

PHASES = ("architecture", "schematic", "layout")
LOCKABLE = ("architecture", "schematic")
CONTRACT_KEYS = ("min", "typ", "max", "value", "unit", "tolerance", "settings", "conditions", "items")
PORT_KEYS = ("direction", "net", "from", "to")
AGENT_ENV = ("CLAUDECODE", "AI_AGENT", "CURSOR_AGENT", "CODEX_SANDBOX", "GEMINI_CLI")


def running_in_agent() -> bool:
    return any(os.environ.get(v) for v in AGENT_ENV)


# ---- snapshots ------------------------------------------------------------
def _contract(items: Any) -> dict:
    out = {}
    for c in items or []:
        if isinstance(c, dict) and "param" in c:
            out[str(c["param"])] = {k: c[k] for k in CONTRACT_KEYS if k in c}
    return out


def _list(x: Any) -> list:
    return [i for i in x or [] if isinstance(i, dict)] if isinstance(x, list) else []


def architecture_snapshot(requirements: Any, architecture: Any) -> dict:
    """Locked part of the architecture phase: requirement targets and every contract, port and connection.
    Prose (names, purpose, derivations, notes), provenance and open issues stay editable."""
    req = requirements if isinstance(requirements, dict) else {}
    arch = architecture if isinstance(architecture, dict) else {}
    return {
        "requirements": {
            str(r.get("id")): {"title": r.get("title"), "value": r.get("value")} for r in _list(req.get("requirements"))
        },
        "board_ports": {
            str(p.get("id")): {"pins": p.get("pins"), "refdes": p.get("refdes"), "contract": _contract(p.get("contract"))}
            for p in _list(arch.get("board_ports"))
        },
        "blocks": {
            str(b.get("id")): {
                "instances": b.get("instances"),
                "ports": {str(p.get("id")): {k: p.get(k) for k in PORT_KEYS if k in p} for p in _list(b.get("ports"))},
                "contract": _contract(b.get("contract")),
            }
            for b in _list(arch.get("blocks"))
        },
        "system": _contract(arch.get("system")),
        "connections": [{k: c.get(k) for k in ("from", "to", "net") if k in c} for c in _list(arch.get("connections"))],
    }


def snapshot(d: Dossier, phase: str) -> dict:
    if phase == "architecture":
        return architecture_snapshot(d.yaml("requirements").data, d.yaml("architecture").data)
    if phase == "schematic":
        sch = d.cad_schematic
        if not sch or not sch.exists():
            raise kicad.KicadError("no schematic")
        return kicad.schematic_snapshot(kicad.read_schematic(sch))
    raise ValueError(phase)


def digest(snap: dict) -> str:
    return sha256_bytes(json.dumps(snap, sort_keys=True, ensure_ascii=False).encode("utf-8"))


# ---- diff ----------------------------------------------------------------
def _flatten(obj: Any, prefix: str = "") -> dict[str, Any]:
    if isinstance(obj, dict) and obj:
        out: dict[str, Any] = {}
        for k, v in obj.items():
            out.update(_flatten(v, f"{prefix}.{k}" if prefix else str(k)))
        return out
    if isinstance(obj, list) and obj and all(isinstance(i, dict) for i in obj):
        out = {}
        for i, v in enumerate(obj):
            out.update(_flatten(v, f"{prefix}[{i}]"))
        return out
    return {prefix: obj}


def _fmt(v: Any) -> str:
    if isinstance(v, (list, dict)):
        return json.dumps(v, ensure_ascii=False)
    return "∅" if v is None else str(v)


def diff(old: dict, new: dict) -> list[str]:
    a, b = _flatten(old), _flatten(new)
    lines = []
    for key in sorted(set(a) | set(b)):
        if key not in b:
            lines.append(f"  - {key}: {_fmt(a[key])}")
        elif key not in a:
            lines.append(f"  + {key}: {_fmt(b[key])}")
        elif a[key] != b[key]:
            lines.append(f"  ~ {key}: {_fmt(a[key])} → {_fmt(b[key])}")
    return lines


# ---- lock files --------------------------------------------------------------
def read_lock(d: Dossier, phase: str) -> dict | None:
    path = d.lock_path(phase)
    if not path.exists():
        return None
    from .model import parse_yaml

    data = parse_yaml(path.read_text(encoding="utf-8"))
    return data if isinstance(data, dict) else None


def write_lock(d: Dossier, phase: str, by: str, record: str | None, snap: dict, today: str) -> Path:
    path = d.lock_path(phase)
    previous = read_lock(d, phase)
    history = list((previous or {}).get("history") or [])
    if previous:
        history.append({k: previous.get(k) for k in ("approved_by", "approved_on", "record", "sha256")})
    data = {
        "phase": phase,
        "approved_by": by,
        "approved_on": today,
        "record": record,
        "sha256": digest(snap),
        "tool": f"hwd {__version__}",
        "history": history,
        "snapshot": snap,
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    header = (
        "# Phase lock written by `hwd approve`. Do not edit: `hwd check` compares the design against it.\n"
    )
    path.write_text(header + yaml.safe_dump(data, sort_keys=False, allow_unicode=True, width=100), encoding="utf-8")
    return path


def today() -> str:
    return dt.date.today().isoformat()
