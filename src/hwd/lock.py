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


from . import __version__, kicad
from .model import Dossier, sha256_bytes
from .sign import dump

PHASES = ("architecture", "schematic", "layout")
LOCKABLE = ("architecture", "schematic")
# The phase each phase is designed against. Re-approving it with a different contract sends the
# phases below back to review.
UPSTREAM = {"schematic": "architecture", "layout": "schematic"}
# Snapshot format written by this version (see kicad.schematic_snapshot). Locks without the key are format 1.
SNAPSHOT_FORMAT = 2
CONTRACT_KEYS = ("min", "typ", "max", "value", "unit", "tolerance", "settings", "conditions", "items")
PORT_KEYS = ("direction", "net", "from", "to")
# Variables an AI agent sets for the commands it runs. Codex sets CODEX_SANDBOX only in the macOS
# sandbox; on Linux (0.177, ChatGPT desktop app) it sets CODEX_THREAD_ID and CODEX_TOOL_CALL_ID instead.
# Not a blanket CODEX_*: people keep CODEX_HOME in their own shell.
AGENT_ENV = ("CLAUDECODE", "AI_AGENT", "CURSOR_AGENT", "CODEX_SANDBOX", "CODEX_THREAD_ID", "CODEX_TOOL_CALL_ID",
             "GEMINI_CLI")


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


def snapshot(d: Dossier, phase: str, fmt: int = SNAPSHOT_FORMAT) -> dict:
    """Current snapshot of a phase, in format `fmt` (pass the lock's format to compare with it)."""
    if phase == "architecture":
        return architecture_snapshot(d.yaml("requirements").data, d.yaml("architecture").data)
    if phase == "schematic":
        sch = d.cad_schematic
        if not sch or not sch.exists():
            raise kicad.KicadError("no schematic")
        return kicad.schematic_snapshot(kicad.read_schematic(sch), fmt)
    raise ValueError(phase)


def snapshot_format(lk: dict | None) -> int:
    fmt = (lk or {}).get("format", 1)
    return fmt if isinstance(fmt, int) else 1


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


def _scalars(v: Any) -> bool:
    return isinstance(v, list) and all(not isinstance(i, (list, dict)) for i in v)


def _match_unnamed_nets(old: dict, new: dict) -> dict:
    """Give each unlabelled net of `new` the key it had in `old` when they share pins.

    An unlabelled net is keyed by its first pin (`net@C1.2`); adding a pin that sorts first changes
    that key. Matching by shared pins shows it as one net that gained a pin, not as one net removed
    and another added. Only for display: whether something changed does not depend on it.
    """
    on, nn = old.get("nets"), new.get("nets")
    if not isinstance(on, dict) or not isinstance(nn, dict):
        return new
    prefix = kicad.UNNAMED_PREFIX
    gone = [k for k in on if k.startswith(prefix) and k not in nn]
    fresh = [k for k in nn if k.startswith(prefix) and k not in on]
    if not gone or not fresh:
        return new
    nets = dict(nn)
    for k in gone:
        shared = {f: len(set(on[k]) & set(nets[f])) for f in fresh if f in nets}
        best = max(shared, key=shared.get, default=None)
        if best and shared[best]:
            nets[k] = nets.pop(best)
            fresh.remove(best)
    return {**new, "nets": nets}


def diff(old: dict, new: dict) -> list[str]:
    a, b = _flatten(old), _flatten(_match_unnamed_nets(old, new))
    lines = []
    for key in sorted(set(a) | set(b)):
        if key not in b:
            lines.append(f"  - {key}: {_fmt(a[key])}")
        elif key not in a:
            lines.append(f"  + {key}: {_fmt(b[key])}")
        elif a[key] != b[key]:
            if _scalars(a[key]) and _scalars(b[key]):
                # lists of values (a net's pins, selectable settings): say what came and went
                gained = [f"+{_fmt(x)}" for x in b[key] if x not in a[key]]
                lost = [f"−{_fmt(x)}" for x in a[key] if x not in b[key]]
                if gained or lost:
                    lines.append(f"  ~ {key}: {' '.join(gained + lost)}")
                    continue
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


def upstream_ref(d: Dossier, phase: str) -> dict | None:
    """The approval of the phase above, as recorded in a new lock of `phase` (None for the first phase)."""
    up = UPSTREAM.get(phase)
    if not up:
        return None
    lk = read_lock(d, up)
    return {
        "phase": up,
        "sha256": (lk or {}).get("sha256"),
        "approved_by": (lk or {}).get("approved_by"),
        "approved_on": (lk or {}).get("approved_on"),
    }


def upstream_status(d: Dossier, phase: str, lk: dict) -> tuple[str, dict] | None:
    """Whether the approval of `phase` still stands on the current approval of the phase above.

    Returns None when it does (or when there is nothing to compare), else (kind, details) with kind:
      * "stale"      the phase above was re-approved with a different contract since;
      * "unapproved" `phase` was approved before the phase above was;
      * "withdrawn"  the phase above was approved then and its lock is gone now;
      * "legacy"     the lock was written by hwd 0.1.0 and does not record the phase above.
    The contract digest of an approval only changes with the contract, so re-approving the phase
    above with the same contract (prose edits, a new review record) does not send `phase` back.
    """
    up = UPSTREAM.get(phase)
    if not up:
        return None
    up_lock = read_lock(d, up)
    recorded = lk.get("upstream") if isinstance(lk.get("upstream"), dict) else None
    details = {
        "up": up,
        "up_by": (up_lock or {}).get("approved_by"),
        "up_on": (up_lock or {}).get("approved_on"),
        "then": (recorded or {}).get("approved_on"),
    }
    if "upstream" not in lk:
        return ("legacy", details) if up_lock else None
    recorded_sha = (recorded or {}).get("sha256")
    if not up_lock:
        return ("withdrawn", details) if recorded_sha else None
    if not recorded_sha:
        return "unapproved", details
    if recorded_sha != up_lock.get("sha256"):
        return "stale", details
    return None


def write_lock(d: Dossier, phase: str, by: str, record: str | None, snap: dict, today: str,
               signatures: list[dict] | None = None) -> Path:
    path = d.lock_path(phase)
    previous = read_lock(d, phase)
    history = list((previous or {}).get("history") or [])
    if previous:
        history.append({k: previous.get(k) for k in ("approved_by", "approved_on", "record", "sha256", "signatures")
                        if k in previous})
    data = {
        "phase": phase,
        "approved_by": by,
        "approved_on": today,
        "record": record,
        "sha256": digest(snap),
        "tool": f"hwd {__version__}",
        "format": SNAPSHOT_FORMAT,
    }
    if phase in UPSTREAM:
        data["upstream"] = upstream_ref(d, phase)
    if signatures:
        data["signatures"] = signatures
    data |= {"history": history, "snapshot": snap}
    path.parent.mkdir(parents=True, exist_ok=True)
    header = (
        "# Phase lock written by `hwd approve`. Do not edit: `hwd check` compares the design against it.\n"
    )
    path.write_text(header + dump(data), encoding="utf-8")
    return path


def today() -> str:
    return dt.date.today().isoformat()
