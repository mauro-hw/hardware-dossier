"""Cross references between dossier files.

Grammar (SPEC.md §References):

    R3, R3b                   requirement
    OPT-01                    option
    ISSUE-02                  open issue
    M1, measurement:M1        measurement (planned or done)
    decision:2                decision record
    part:K-LC2, part:K-LC2#vcc  part card (and one of its values)
    system.<param>            system contract
    board_ports.<id>[.<pin>]  board port
    <block>[.<param|port>]    block, contract parameter or port; <block>[I] picks an instance
    simulation, inspection:layout, inspection:schematic   verification methods
    path/to/file.md[#anchor]  file in the repository

An optional "architecture." prefix is accepted.
"""

from __future__ import annotations

import re

from .model import Dossier

VERIFY_WORDS = {"simulation", "inspection:layout", "inspection:schematic", "inspection:review"}
_BLOCK_REF = re.compile(r"^(?P<block>[a-z][a-z0-9_]*)(?:\[(?P<inst>[^\]]+)\])?(?:\.(?P<member>[A-Za-z0-9_]+))?$")


class RefIndex:
    def __init__(self, d: Dossier):
        self.d = d
        self.requirements = {r.get("id") for r in d.requirements}
        self.blocks: dict[str, dict] = {}
        for b in d.blocks:
            self.blocks[b.get("id")] = {
                "params": {c.get("param") for c in b.get("contract") or [] if isinstance(c, dict)},
                "ports": {p.get("id") for p in b.get("ports") or [] if isinstance(p, dict)},
                "instances": set(b.get("instances") or []),
            }
        self.system = {c.get("param") for c in d.system}
        self.board_ports = {
            p.get("id"): {str(k) for k in (p.get("pins") or {})} | {str(v) for v in (p.get("pins") or {}).values()}
            for p in d.board_ports
        }
        self.options = {o.get("id") for o in d.options}
        self.issues = {i.get("id") for i in d.open_issues}
        self.measurements = {m.get("id") for m in d.measurements_planned}
        self.measurements |= {m.meta.get("id") for m in d.measurements if isinstance(m.meta, dict)}
        self.decisions = {m.meta.get("id") for m in d.decisions if isinstance(m.meta, dict)}
        self.parts = {}
        for stem, doc in d.parts.items():
            values = doc.data.get("values") if isinstance(doc.data, dict) else None
            self.parts[stem] = {v.get("id") for v in values or [] if isinstance(v, dict)}

    def check(self, ref: str) -> str | None:
        """None if the reference resolves, else the message key to report ('bad_ref' or 'bad_path')."""
        ref = str(ref).strip()
        if ref.startswith("architecture."):
            ref = ref[len("architecture."):]
        if ref in VERIFY_WORDS:
            return None
        if re.fullmatch(r"R\d+[a-z]?", ref):
            return None if ref in self.requirements else "bad_ref"
        if re.fullmatch(r"OPT-\d+", ref):
            return None if ref in self.options else "bad_ref"
        if re.fullmatch(r"ISSUE-\d+", ref):
            return None if ref in self.issues else "bad_ref"
        m = re.fullmatch(r"(?:measurement:)?(M\d+)", ref)
        if m:
            return None if m.group(1) in self.measurements else "bad_ref"
        m = re.fullmatch(r"decision:(\d+)", ref)
        if m:
            return None if int(m.group(1)) in self.decisions else "bad_ref"
        m = re.fullmatch(r"part:([^#]+)(?:#(.+))?", ref)
        if m:
            stem, value = m.groups()
            if stem not in self.parts:
                return "bad_ref"
            return None if value is None or value in self.parts[stem] or value == "pinout" else "bad_ref"
        if ref.startswith("system."):
            return None if ref[7:] in self.system else "bad_ref"
        if ref.startswith("board_ports."):
            parts = ref.split(".")
            if parts[1] not in self.board_ports:
                return "bad_ref"
            return None if len(parts) == 2 or parts[2] in self.board_ports[parts[1]] else "bad_ref"
        m = _BLOCK_REF.match(ref)
        if m and m.group("block") in self.blocks:
            blk = self.blocks[m.group("block")]
            inst = m.group("inst")
            if inst and inst != "x" and inst not in blk["instances"]:
                return "bad_ref"
            member = m.group("member")
            if member and member not in blk["params"] and member not in blk["ports"]:
                return "bad_ref"
            return None
        if "/" in ref or re.search(r"\.(md|ya?ml|pdf|kicad_\w+)(#.*)?$", ref):
            path = ref.split("#", 1)[0]
            if path.startswith(("http://", "https://")):
                return None
            return None if (self.d.root / path).exists() else "bad_path"
        return "bad_ref"
