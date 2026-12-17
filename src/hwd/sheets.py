"""Architecture → KiCad: the block diagram as the root sheet of a hierarchical schematic.

`hwd sheets` draws in the root schematic of the KiCad project:

* one hierarchical sheet per block (one per instance, all sharing the block's file), and one
  `external_ports` sheet for the board's connectors;
* a sheet pin per port, named like the port in capitals (in → input, out → output, inout →
  bidirectional, power → passive): inputs and power on the left, outputs on the right;
* a short wire and a label with the net name on each pin, so pins on the same net connect.

It creates the file of each sheet, with a hierarchical label per port, if it does not exist. After
that it only adds what is missing: it never moves or deletes what a person changed in KiCad (a sheet
only grows to fit a new pin), and it reports what the architecture no longer has. New files are
written in KiCad 9's format, which KiCad 9 and 10 open.
"""

from __future__ import annotations

import math
import re
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from . import __version__
from .model import Dossier

KICAD9_SCH = "20250114"
EXTERNAL = "external_ports"
GRID = 2.54
STUB = 2 * GRID
CHAR = 1.05  # mm per character of 1.27 mm text, roughly
SHAPES = {"in": "input", "out": "output", "inout": "bidirectional", "power": "passive"}
NET_NAME = re.compile(r"^[A-Za-z0-9_+\-.~/]+$")
PAPERS = [("A4", 297, 210), ("A3", 420, 297), ("A2", 594, 420), ("A1", 841, 594), ("A0", 1189, 841)]
_BLOCK_REF = re.compile(r"^(?P<block>[a-z][a-z0-9_]*)(?:\[(?P<inst>[^\]]+)\])?(?:\.(?P<member>[A-Za-z0-9_]+))?$")


class SheetsError(Exception):
    pass


# ---- s-expressions --------------------------------------------------------------------------
@dataclass
class Node:
    items: list
    start: int
    end: int = -1

    @property
    def head(self) -> str | None:
        return self.items[0] if self.items and isinstance(self.items[0], str) else None

    def all(self, name: str) -> list[Node]:
        return [n for n in self.items if isinstance(n, Node) and n.head == name]

    def first(self, name: str) -> Node | None:
        found = self.all(name)
        return found[0] if found else None

    def nums(self) -> list[float]:
        out = []
        for x in self.items[1:]:
            try:
                out.append(float(x))
            except (TypeError, ValueError):
                pass
        return out

    def prop(self, name: str) -> str | None:
        for p in self.all("property"):
            if len(p.items) > 2 and p.items[1] == name:
                return p.items[2]
        return None


def parse(text: str) -> Node:
    stack: list[Node] = []
    i, n = 0, len(text)
    while i < n:
        c = text[i]
        if c == "(":
            node = Node([], i)
            if stack:
                stack[-1].items.append(node)
            stack.append(node)
            i += 1
        elif c == ")":
            if not stack:
                raise SheetsError("unbalanced parentheses")
            node = stack.pop()
            node.end = i + 1
            if not stack:
                return node
            i += 1
        elif c == '"':
            j, buf = i + 1, []
            while j < n and text[j] != '"':
                if text[j] == "\\" and j + 1 < n:
                    buf.append("\n" if text[j + 1] == "n" else text[j + 1])
                    j += 2
                else:
                    buf.append(text[j])
                    j += 1
            if stack:
                stack[-1].items.append("".join(buf))
            i = j + 1
        elif c.isspace():
            i += 1
        else:
            j = i
            while j < n and not text[j].isspace() and text[j] not in '()"':
                j += 1
            if stack:
                stack[-1].items.append(text[i:j])
            i = j
    raise SheetsError("not a KiCad file")


class Sym(str):
    """A bare symbol in an s-expression (not quoted)."""


def _atom(x: Any) -> str:
    if isinstance(x, Sym):
        return str(x)
    if isinstance(x, bool):
        return "yes" if x else "no"
    if isinstance(x, (int, float)):
        text = f"{x:.4f}".rstrip("0").rstrip(".")
        return "0" if text in ("-0", "") else text
    return '"' + str(x).replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + '"'


def fmt(x: list, depth: int = 1) -> str:
    """KiCad's layout: atoms on the first line, each sub-list on its own line, one tab per level."""
    lead = []
    rest = list(x)
    while rest and not isinstance(rest[0], list):
        lead.append(_atom(rest.pop(0)))
    if not rest:
        return "(" + " ".join(lead) + ")"
    tabs = "\t" * (depth + 1)
    inner = "".join(f"\n{tabs}{fmt(item, depth + 1) if isinstance(item, list) else _atom(item)}" for item in rest)
    return "(" + " ".join(lead) + inner + "\n" + "\t" * depth + ")"


def S(name: str) -> Sym:
    return Sym(name)


def _effects(justify: str) -> list:
    return [S("effects"), [S("font"), [S("size"), 1.27, 1.27]], [S("justify"), *map(S, justify.split())]]


def _uuid() -> str:
    return str(uuid.uuid4())


def _up(v: float) -> float:
    return math.ceil(round(v / GRID, 6)) * GRID


# ---- what the architecture asks for ---------------------------------------------------------
@dataclass
class Pin:
    name: str
    direction: str  # in, out, inout, power
    net: str
    side: str = ""

    def __post_init__(self) -> None:
        if not self.side:
            self.side = "left" if self.direction in ("in", "power") else "right"


@dataclass
class Want:
    name: str
    file: str
    title: str
    pins: list[Pin]
    note: str = ""


def _list(v: Any) -> list:
    if v is None:
        return []
    return list(v) if isinstance(v, (list, tuple)) else [v]


class _Nets:
    """Endpoints (a block instance's port, a connector pin) joined into nets, and the nets' names."""

    def __init__(self) -> None:
        self.parent: dict = {}
        self.named: dict = {}  # endpoint -> explicit names, in order

    def add(self, e: tuple) -> None:
        self.parent.setdefault(e, e)

    def find(self, e: tuple) -> tuple:
        self.add(e)
        while self.parent[e] != e:
            self.parent[e] = self.parent[self.parent[e]]
            e = self.parent[e]
        return e

    def union(self, a: tuple, b: tuple) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.parent[rb] = ra

    def name(self, e: tuple, net: str) -> None:
        self.add(e)
        self.named.setdefault(e, []).append(net)


class Architecture:
    """The sheets the architecture asks for: blocks (and their instances) and the external ports."""

    def __init__(self, d: Dossier):
        self.d = d
        self.skipped: list[str] = []
        self.conflicts: list[list[str]] = []
        self.blocks = {b.get("id"): b for b in d.blocks if isinstance(b, dict) and b.get("id")}
        self.board_ports = {p.get("id"): {str(k): str(v) for k, v in (p.get("pins") or {}).items()}
                            for p in d.board_ports if isinstance(p, dict) and p.get("id")}
        self.sheets_of = {bid: self._sheet_names(b) for bid, b in self.blocks.items()}
        self.nets = _Nets()
        self._join()
        self.net_of = self._names()

    @staticmethod
    def _sheet_names(b: dict) -> list[tuple[str | None, str]]:
        inst = [str(i) for i in b.get("instances") or []]
        given = [str(g).strip("/").split("/")[-1] for g in _list(b.get("sheet"))]
        if not inst:
            return [(None, given[0] if given else b["id"])]
        names = given if len(given) == len(inst) else [f"{b['id']}_{i}" for i in inst]
        return list(zip(inst, names))

    def _endpoints(self, ref: Any, inst: str | None = None) -> list[tuple] | None:
        ref = str(ref).strip()
        ref = ref.removeprefix("architecture.")
        if ref.startswith("board_ports."):
            parts = ref.split(".", 2)
            pins = self.board_ports.get(parts[1]) if len(parts) > 1 else None
            if pins is None:
                return None
            if len(parts) == 3:
                key = parts[2]
                if key in pins:
                    return [("ext", parts[1], key)]
                by_net = [k for k, v in pins.items() if v == key]
                return [("ext", parts[1], by_net[0])] if by_net else None
            return [("ext", parts[1], next(iter(pins)))] if len(pins) == 1 else None
        m = _BLOCK_REF.match(ref)
        if not m or m["block"] not in self.blocks or not m["member"]:
            return None
        b = self.blocks[m["block"]]
        if m["member"] not in {p.get("id") for p in b.get("ports") or [] if isinstance(p, dict)}:
            return None
        sheets = self.sheets_of[m["block"]]
        want = m["inst"] if m["inst"] not in (None, "x") else None
        if m["inst"] == "x":
            want = inst
        if want is None and inst is not None and any(i == inst for i, _ in sheets):
            want = inst  # an instanced block named without an instance pairs with the current instance
        chosen = [name for i, name in sheets if want is None or i == want]
        return [("port", name, m["member"]) for name in chosen] or None

    def _join(self) -> None:
        nets = self.nets
        for bid, pins in self.board_ports.items():
            for k, v in pins.items():
                nets.add(("ext", bid, k))
                if NET_NAME.match(v):
                    nets.name(("ext", bid, k), v)
        for bid, b in self.blocks.items():
            for p in b.get("ports") or []:
                if not isinstance(p, dict) or not p.get("id"):
                    continue
                for inst, sheet in self.sheets_of[bid]:
                    e = ("port", sheet, p["id"])
                    nets.add(e)
                    if p.get("net"):
                        nets.name(e, str(p["net"]))
                    for key in ("from", "to"):
                        v = p.get(key)
                        refs = _list(v.get(inst) if inst else None) if isinstance(v, dict) else _list(v)
                        for r in refs:
                            got = self._endpoints(r, inst)
                            if got is None:
                                self._skip(r)
                            for other in got or []:
                                nets.union(e, other)
        for c in self.d.architecture.get("connections") or []:
            if not isinstance(c, dict):
                continue
            refs = [c.get("from"), *_list(c.get("to"))]
            xs = [str(r) for r in refs if "[x]" in str(r)]
            insts: list[str | None] = [None]
            if xs:
                found = sorted({i for r in xs for i, _ in self.sheets_of.get(str(r).split("[")[0], []) if i})
                insts = found or [None]
            for inst in insts:
                eps: list[tuple] = []
                for r in refs:
                    got = self._endpoints(str(r).replace("[x]", f"[{inst}]") if inst else r, inst)
                    if got is None:
                        self._skip(r)
                    eps += got or []
                for e in eps[1:]:
                    nets.union(eps[0], e)
                if eps and c.get("net"):
                    nets.name(eps[0], f"{c['net']}_{inst}" if inst and len(insts) > 1 else str(c["net"]))
        # labels with the same name are the same net in KiCad
        by_name: dict[str, tuple] = {}
        for e, names in nets.named.items():
            for n in names:
                if n in by_name:
                    nets.union(by_name[n], e)
                else:
                    by_name[n] = e

    def _skip(self, ref: Any) -> None:
        if str(ref) not in self.skipped:
            self.skipped.append(str(ref))

    def _names(self) -> dict[tuple, str]:
        groups: dict[tuple, list[tuple]] = {}
        for e in self.nets.parent:
            groups.setdefault(self.nets.find(e), []).append(e)
        out = {}
        for members in groups.values():
            names = []
            for e in members:
                for n in self.nets.named.get(e, []):
                    if n not in names:
                        names.append(n)
            if len(names) > 1:
                self.conflicts.append(names)
            name = names[0] if names else self._derived(members)
            for e in members:
                out[e] = name
        return out

    def _direction(self, e: tuple) -> str | None:
        if e[0] != "port":
            return None
        for bid, sheets in self.sheets_of.items():
            if any(s == e[1] for _, s in sheets):
                for p in self.blocks[bid].get("ports") or []:
                    if isinstance(p, dict) and p.get("id") == e[2]:
                        return p.get("direction")
        return None

    def _derived(self, members: list[tuple]) -> str:
        drivers = [e for e in members if self._direction(e) == "out"] or [e for e in members if e[0] == "ext"]
        e = min(drivers or members)
        return re.sub(r"[^A-Za-z0-9_+\-.]", "_", f"{e[1]}_{e[2]}").upper()

    def wanted(self, root_stem: str) -> list[Want]:
        out: list[Want] = []
        if self.board_ports:
            pins: dict[str, Pin] = {}
            for bid, ports in self.board_ports.items():
                for k in ports:
                    net = self.net_of[("ext", bid, k)]
                    dirs = {self._direction(e) for e, n in self.net_of.items() if n == net and e[0] == "port"}
                    if dirs == {"in"}:
                        direction = "out"
                    elif dirs == {"out"}:
                        direction = "in"
                    elif "inout" in dirs and dirs <= {"in", "out", "inout"}:
                        direction = "inout"
                    else:
                        direction = "power"
                    pins.setdefault(net, Pin(net, direction, net, side="right"))
            out.append(Want(EXTERNAL, self._file(EXTERNAL, root_stem), "External ports", list(pins.values()),
                            "The board's connectors, and their protection and filtering."))
        for bid, b in self.blocks.items():
            pins_b = [p for p in b.get("ports") or [] if isinstance(p, dict) and p.get("id")]
            for _, sheet in self.sheets_of[bid]:
                out.append(Want(sheet, self._file(bid, root_stem), str(b.get("name") or bid),
                                [Pin(p["id"].upper(), str(p.get("direction") or "inout"),
                                     self.net_of[("port", sheet, p["id"])])
                                 for p in pins_b], str(b.get("purpose") or "")))
        return out

    @staticmethod
    def _file(stem: str, root_stem: str) -> str:
        return f"{stem}_block.kicad_sch" if stem == root_stem else f"{stem}.kicad_sch"


# ---- what the root schematic has ----------------------------------------------------------
@dataclass
class Existing:
    name: str
    file: str
    x: float
    y: float
    w: float
    h: float
    pins: dict[str, tuple[float, float]]
    node: Node


def _existing_sheets(root: Node) -> list[Existing]:
    out = []
    for s in root.all("sheet"):
        at, size = s.first("at"), s.first("size")
        if not at or not size or len(at.nums()) < 2 or len(size.nums()) < 2:
            continue
        pins = {}
        for p in s.all("pin"):
            pat = p.first("at")
            if len(p.items) > 1 and pat and len(pat.nums()) >= 2:
                pins[p.items[1]] = (pat.nums()[0], pat.nums()[1])
        out.append(Existing(s.prop("Sheetname") or "", s.prop("Sheetfile") or "", *at.nums()[:2], *size.nums()[:2],
                            pins, s))
    return out


def _max_y(root: Node) -> float:
    best = 0.0

    def walk(n: Node) -> None:
        nonlocal best
        for it in n.items:
            if isinstance(it, Node):
                if it.head in ("at", "xy") and len(it.nums()) >= 2:
                    best = max(best, it.nums()[1])
                walk(it)

    for top in root.items:
        if isinstance(top, Node) and top.head not in ("lib_symbols", "title_block", "sheet_instances"):
            walk(top)
    for s in _existing_sheets(root):
        best = max(best, s.y + s.h)
    return best


def _pages(root: Node) -> list[int]:
    out = []
    for s in root.all("sheet"):
        for inst in s.all("instances"):
            for proj in inst.all("project"):
                for path in proj.all("path"):
                    page = path.first("page")
                    if page and len(page.items) > 1 and str(page.items[1]).isdigit():
                        out.append(int(page.items[1]))
    return out


# ---- drawing --------------------------------------------------------------------------------
def _pin_items(pin: Pin, x: float, y: float) -> list[list]:
    """The sheet pin, a wire out of it and a label with the net at the end of the wire."""
    left = pin.side == "left"
    end = x - STUB if left else x + STUB
    return [
        [S("pin"), pin.name, S(SHAPES.get(pin.direction, "passive")), [S("at"), x, y, 180 if left else 0],
         [S("uuid"), _uuid()], _effects("left" if left else "right")],
        [S("wire"), [S("pts"), [S("xy"), x, y], [S("xy"), end, y]], [S("stroke"), [S("width"), 0], [S("type"), S("default")]],
         [S("uuid"), _uuid()]],
        [S("label"), pin.net, [S("at"), end, y, 180 if left else 0],
         _effects("right bottom" if left else "left bottom"), [S("uuid"), _uuid()]],
    ]


def _size(w: Want) -> tuple[float, float]:
    left = [p.name for p in w.pins if p.side == "left"]
    right = [p.name for p in w.pins if p.side == "right"]
    width = _up(max(25.4, (max(map(len, left), default=0) + max(map(len, right), default=0)) * CHAR + 10.16,
                    len(w.name) * CHAR * 1.2))
    height = _up(max(len(left), len(right), 1) * GRID + GRID)
    return width, height


def _label_len(w: Want, side: str) -> float:
    return max((len(p.net) for p in w.pins if p.side == side), default=0) * CHAR


def _ranks(wants: list[Want]) -> dict[str, int]:
    """Columns from left to right, following the signal: whoever drives a net sits left of whoever reads it."""
    drivers: dict[str, set[str]] = {}
    readers: dict[str, set[str]] = {}
    for w in wants:
        for p in w.pins:
            if p.direction == "out":
                drivers.setdefault(p.net, set()).add(w.name)
            elif p.direction == "in":
                readers.setdefault(p.net, set()).add(w.name)
    pred = {w.name: set() for w in wants}
    for net, rs in readers.items():
        for r in rs:
            pred[r] |= drivers.get(net, set()) - {r}
    rank = {w.name: (0 if w.name == EXTERNAL else 1) for w in wants}
    for _ in range(len(wants)):
        changed = False
        for w in wants:
            if w.name == EXTERNAL:
                continue
            r = max([1, *[rank[p] + 1 for p in pred[w.name] if p != EXTERNAL]])
            if r != rank[w.name] and r <= len(wants):
                rank[w.name], changed = r, True
        if not changed:
            break
    return rank


def _layout(wants: list[Want], top: float) -> dict[str, tuple[float, float, float, float]]:
    ranks = _ranks(wants)
    columns: dict[int, list[Want]] = {}
    for w in wants:
        columns.setdefault(ranks[w.name], []).append(w)
    out = {}
    x_prev_end = 25.4
    for c in sorted(columns):
        col = columns[c]
        sizes = {w.name: _size(w) for w in col}
        x = _up(x_prev_end + max(_label_len(w, "left") for w in col) + STUB + 2 * GRID)
        y = _up(top)
        for w in col:
            width, height = sizes[w.name]
            out[w.name] = (x, y, width, height)
            y = _up(y + height + 15.24)
        x_prev_end = x + max(sizes[w.name][0] for w in col) + STUB + max(_label_len(w, "right") for w in col) + 5.08
    return out


def _sheet(w: Want, x: float, y: float, width: float, height: float, project: str, root_uuid: str, page: int) -> str:
    items: list = [S("sheet"), [S("at"), x, y], [S("size"), width, height],
                   [S("stroke"), [S("width"), 0.1524], [S("type"), S("solid")]],
                   [S("fill"), [S("color"), 0, 0, 0, 0.0]],
                   [S("uuid"), _uuid()],
                   [S("property"), "Sheetname", w.name, [S("at"), x, y - 0.7116, 0], _effects("left bottom")],
                   [S("property"), "Sheetfile", w.file, [S("at"), x, y + height + 0.5876, 0], _effects("left top")]]
    extra = []
    for side, px in (("left", x), ("right", x + width)):
        for k, p in enumerate(q for q in w.pins if q.side == side):
            pin, wire, label = _pin_items(p, px, y + GRID * (k + 1))
            items.append(pin)
            extra += [wire, label]
    items.append([S("instances"), [S("project"), project, [S("path"), "/" + root_uuid, [S("page"), str(page)]]]])
    return "".join(fmt(i) + "\n\t" for i in [items, *extra])


def _child(w: Want) -> str:
    """A new sheet file: title, and a hierarchical label per port (inputs and power left, outputs right)."""
    body: list = [S("kicad_sch"), [S("version"), S(KICAD9_SCH)], [S("generator"), "hwd"],
                  [S("generator_version"), __version__], [S("uuid"), _uuid()], [S("paper"), "A4"],
                  [S("title_block"), [S("title"), w.title],
                   *([[S("comment"), 1, w.note]] if w.note else []),
                   [S("comment"), 2, "Sheet drawn by hwd sheets from architecture/architecture.yaml"]],
                  [S("lib_symbols")]]
    body += _hier_labels(w.pins, {})
    return fmt(body, 0) + "\n"


def _hier_labels(pins: list[Pin], start: dict[str, tuple[float, float]]) -> list[list]:
    """Hierarchical labels for pins, stacked on each side from `start` (side → x, last y)."""
    out = []
    pos = {"left": start.get("left", (50.8, 45.72)), "right": start.get("right", (231.14, 45.72))}
    for p in pins:
        x, y = pos[p.side]
        y += 5.08
        pos[p.side] = (x, y)
        left = p.side == "left"
        out.append([S("hierarchical_label"), p.name, [S("shape"), S(SHAPES.get(p.direction, "passive"))],
                    [S("at"), x, y, 180 if left else 0], _effects("right" if left else "left"), [S("uuid"), _uuid()]])
    return out


def _paper_for(width: float, height: float, current: str | None) -> str | None:
    """A bigger landscape paper if the drawing does not fit the current one; None to keep it."""
    sizes = {n: (w, h) for n, w, h in PAPERS}
    cur = sizes.get(current or "A4", (297, 210))
    if width <= cur[0] and height <= cur[1]:
        return None
    for n, w, h in PAPERS:
        if width <= w and height <= h and w * h > cur[0] * cur[1]:
            return n
    return PAPERS[-1][0]


# ---- plan and apply --------------------------------------------------------------------------
@dataclass
class Plan:
    root: Path
    writes: dict[Path, str] = field(default_factory=dict)
    added_sheets: list[str] = field(default_factory=list)
    added_pins: list[tuple[str, str]] = field(default_factory=list)
    grown: list[str] = field(default_factory=list)
    created: list[Path] = field(default_factory=list)
    child_labels: list[tuple[Path, str]] = field(default_factory=list)
    extra_sheets: list[str] = field(default_factory=list)
    extra_pins: list[tuple[str, str]] = field(default_factory=list)
    other_file: list[tuple[str, str, str]] = field(default_factory=list)
    skipped: list[str] = field(default_factory=list)
    conflicts: list[list[str]] = field(default_factory=list)
    existing: list[str] = field(default_factory=list)
    wanted: list[str] = field(default_factory=list)

    @property
    def changes(self) -> bool:
        return bool(self.writes)


def root_schematic(d: Dossier) -> Path | None:
    pro = d.cad_project
    return pro.with_suffix(".kicad_sch") if pro and pro.exists() else None


def plan(d: Dossier) -> Plan:
    root_path = root_schematic(d)
    if not root_path or not root_path.exists():
        raise SheetsError("no_root")
    text = root_path.read_text(encoding="utf-8")
    root = parse(text)
    if root.head != "kicad_sch":
        raise SheetsError("not a KiCad schematic")
    arch = Architecture(d)
    wants = arch.wanted(root_path.stem)
    p = Plan(root_path, skipped=arch.skipped, conflicts=arch.conflicts)
    existing = {s.name: s for s in _existing_sheets(root)}
    wanted_names = {w.name for w in wants}
    p.existing, p.wanted = list(existing), [w.name for w in wants]
    p.extra_sheets = [n for n in existing if n not in wanted_names]
    edits: list[tuple[int, int, str]] = []

    # sheets that exist: missing pins (and the sheet grows to fit them), pins the architecture does not have
    for w in wants:
        s = existing.get(w.name)
        if not s:
            continue
        if Path(s.file).name != w.file:
            p.other_file.append((w.name, s.file, w.file))
        # names compare without case: ports are lowercase ids, pins and labels are written in capitals
        have_pins = {n.upper() for n in s.pins}
        p.extra_pins += [(w.name, n) for n in s.pins if n.upper() not in {q.name.upper() for q in w.pins}]
        missing = [q for q in w.pins if q.name.upper() not in have_pins]
        if not missing:
            continue
        ys = {side: [py for px, py in s.pins.values() if abs(px - (s.x if side == "left" else s.x + s.w)) < 0.01]
              for side in ("left", "right")}
        new_h = s.h
        pin_text, extra_text = "", ""
        for q in missing:
            side_x = s.x if q.side == "left" else s.x + s.w
            y = max(ys[q.side], default=s.y) + GRID
            ys[q.side].append(y)
            if y > s.y + new_h - GRID:
                new_h = _up(y - s.y + GRID)
            pin, wire, label = _pin_items(q, side_x, y)
            pin_text += fmt(pin, 2) + "\n\t\t"
            extra_text += fmt(wire) + "\n\t" + fmt(label) + "\n\t"
            p.added_pins.append((w.name, q.name))
        inst = s.node.first("instances")
        at = inst.start if inst else s.node.end - 1
        edits.append((at, at, pin_text))
        if new_h != s.h:
            size = s.node.first("size")
            edits.append((size.start, size.end, fmt([S("size"), s.w, new_h])))
            for prop in s.node.all("property"):  # the file name sits under the box: it moves down with it
                fat = prop.first("at")
                if len(prop.items) > 1 and prop.items[1] == "Sheetfile" and fat and len(fat.nums()) >= 2:
                    nums = fat.nums()
                    edits.append((fat.start, fat.end, fmt([S("at"), nums[0], nums[1] + new_h - s.h, *nums[2:]])))
            p.grown.append(w.name)
        anchor = root.first("sheet_instances") or root.first("embedded_fonts")
        pos = anchor.start if anchor else root.end - 1
        edits.append((pos, pos, extra_text))

    # new sheets, below whatever the root already has
    new = [w for w in wants if w.name not in existing]
    if new:
        top = (_up(_max_y(root) + 20.32) if existing else 30.48)
        boxes = _layout(new, top)
        uid = root.first("uuid")
        root_uuid = uid.items[1] if uid and len(uid.items) > 1 else _uuid()
        pages = _pages(root)
        page = max(pages, default=1) + 1
        project = d.cad_project.stem
        chunk = ""
        for w in new:
            x, y, width, height = boxes[w.name]
            chunk += _sheet(w, x, y, width, height, project, root_uuid, page)
            page += 1
            p.added_sheets.append(w.name)
        anchor = root.first("sheet_instances") or root.first("embedded_fonts")
        pos = anchor.start if anchor else root.end - 1
        edits.append((pos, pos, chunk))
        right = max(x + w_ + STUB + 30 for x, _, w_, _ in boxes.values()) + 25.4
        bottom = max(y + h for _, y, _, h in boxes.values()) + 20
        paper = root.first("paper")
        bigger = _paper_for(right, bottom, paper.items[1] if paper and len(paper.items) > 1 else None)
        if bigger and paper:
            edits.append((paper.start, paper.end, fmt([S("paper"), bigger])))

    if edits:
        out = text
        for start, end, new_text in sorted(edits, key=lambda e: (e[0], e[1]), reverse=True):
            out = out[:start] + new_text + out[end:]
        p.writes[root_path] = out

    # sheet files: create the missing ones, add the hierarchical labels they lack
    seen: set[Path] = set()
    for w in wants:
        s = existing.get(w.name)
        path = root_path.parent / (s.file if s and s.file else w.file)
        if path in seen:
            continue
        seen.add(path)
        if not path.exists():
            p.writes[path] = _child(w)
            p.created.append(path)
            continue
        child = parse(path.read_text(encoding="utf-8"))
        have = {}
        for h in child.all("hierarchical_label"):
            at = h.first("at")
            if len(h.items) > 1 and at and len(at.nums()) >= 3:
                have[str(h.items[1]).upper()] = at.nums()
        missing = [q for q in w.pins if q.name.upper() not in have]
        if not missing:
            continue
        start = {}
        for side, angle in (("left", 180), ("right", 0)):
            on_side = [v for v in have.values() if round(v[2]) % 360 == angle]
            if on_side:
                start[side] = (on_side[0][0], max(v[1] for v in on_side))
        labels = _hier_labels(missing, start)
        anchor = child.first("sheet_instances") or child.first("embedded_fonts")
        pos = anchor.start if anchor else child.end - 1
        ctext = path.read_text(encoding="utf-8")
        add = "".join(fmt(lab) + "\n\t" for lab in labels)
        if not anchor:
            add = "\t" + add.rstrip("\t")
        p.writes[path] = ctext[:pos] + add + ctext[pos:]
        p.child_labels += [(path, q.name) for q in missing]
    return p


def locked(paths: list[Path]) -> list[Path]:
    """Files open in KiCad (it leaves ~<file>.lck next to them while they are open)."""
    return [f for f in paths if (f.parent / f"~{f.name}.lck").exists() or (f.parent / f"{f.name}.lck").exists()]


def apply(p: Plan) -> None:
    for path, text in p.writes.items():
        path.write_text(text, encoding="utf-8")
