"""KiCad adapter: everything that reads KiCad files goes through kicad-cli (KiCad 9 or later)."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tempfile
import xml.etree.ElementTree as ET
from importlib import resources
from pathlib import Path

MPN_FIELDS = ("MPN", "Mpn", "mpn", "Manufacturer Part Number", "MFR_PN")
MFR_FIELDS = ("Manufacturer", "MANUFACTURER", "Mfr")


class KicadError(RuntimeError):
    pass


def cli() -> str | None:
    return os.environ.get("HWD_KICAD_CLI") or shutil.which("kicad-cli")


def _run(args: list[str], timeout: int = 120) -> subprocess.CompletedProcess:
    exe = cli()
    if not exe:
        raise KicadError("kicad-cli not found")
    proc = subprocess.run([exe, *args], capture_output=True, text=True, timeout=timeout)
    if proc.returncode != 0:
        lines = (proc.stderr or proc.stdout or "").strip().splitlines()
        raise KicadError(lines[-1] if lines else f"kicad-cli exited with {proc.returncode}")
    return proc


def export_netlist(schematic: Path) -> str:
    with tempfile.TemporaryDirectory(prefix="hwd-") as tmp:
        out = Path(tmp) / "netlist.xml"
        _run(["sch", "export", "netlist", "--format", "kicadxml", "-o", str(out), str(schematic)])
        return out.read_text(encoding="utf-8")


def parse_netlist(xml_text: str) -> dict:
    """Components, sheets and nets of a KiCad XML netlist (format kicadxml)."""
    root = ET.fromstring(xml_text)
    components: dict[str, dict] = {}
    for comp in root.iter("comp"):
        ref = comp.get("ref")
        fields = {f.get("name"): (f.text or "") for f in comp.iter("field")}
        props = {p.get("name"): p.get("value") for p in comp.findall("property")}
        sheet = comp.find("sheetpath")
        components[ref] = {
            "value": (comp.findtext("value") or ""),
            "footprint": (comp.findtext("footprint") or ""),
            "mpn": next((fields[k] for k in MPN_FIELDS if fields.get(k)), ""),
            "manufacturer": next((fields[k] for k in MFR_FIELDS if fields.get(k)), ""),
            "dnp": "dnp" in props,
            "exclude_from_bom": "exclude_from_bom" in props,
            "sheet": sheet.get("names") if sheet is not None else "/",
        }
    sheets = [s.get("name") for s in root.iter("sheet")]
    nets: dict[str, list[str]] = {}
    for net in root.iter("net"):
        nodes = sorted(f"{n.get('ref')}.{n.get('pin')}" for n in net.findall("node"))
        nets[net.get("name")] = nodes
    return {"components": components, "sheets": sheets, "nets": nets}


def read_schematic(schematic: Path) -> dict:
    return parse_netlist(export_netlist(schematic))


# Names KiCad gives to nets without a label: "Net-(R1-Pad2)", "Net-(U1-VIN)", "unconnected-(U1-Pad5)",
# optionally after a sheet path. They depend on KiCad's naming heuristics (pin names, pin types, version).
AUTO_NET = re.compile(r"(?:^|/)(?:Net|unconnected)-\(")
UNNAMED_PREFIX = "net@"


def natural_key(text: str) -> list:
    """Sort key that puts R2 before R10 and U1.2 before U1.10."""
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", text)]


def is_auto_net(name: str) -> bool:
    return bool(AUTO_NET.search(name or ""))


def schematic_snapshot(netlist: dict, fmt: int = 2) -> dict:
    """What a schematic approval locks: parts, values, MPN, population and connectivity. Not the drawing.

    Format 2 (default) identifies a net without a label by its first pin in natural order
    (`net@R1.2`) instead of by the name KiCad made up for it, so the lock does not move when KiCad
    renames it (another KiCad version, a pin renamed in the library…), and adding a pin to the net
    shows as one changed net, not as a net removed and another added.
    Format 1 (hwd 0.1.0) keyed every net by its KiCad name; it is kept to read old locks.
    """
    comps = {
        ref: {k: c[k] for k in ("value", "footprint", "mpn", "manufacturer", "dnp")}
        for ref, c in sorted(netlist["components"].items())
    }
    if fmt < 2:
        nets = {name: nodes for name, nodes in sorted(netlist["nets"].items()) if len(nodes) > 0}
        return {"components": comps, "nets": nets}
    nets: dict[str, list[str]] = {}
    for name, nodes in netlist["nets"].items():
        if not nodes:
            continue
        nodes = sorted(nodes, key=natural_key)
        nets[f"{UNNAMED_PREFIX}{nodes[0]}" if is_auto_net(name) else name] = nodes
    return {"components": comps, "nets": dict(sorted(nets.items(), key=lambda kv: natural_key(kv[0])))}


def verify_rules(dru_text: str) -> bool:
    """True if KiCad loads the rules. kicad-cli silently ignores a .kicad_dru with a syntax error,
    so the rules are loaded on a canary board together with a rule that must fire."""
    canary = resources.files("hwd").joinpath("kicad/canary.kicad_pcb").read_text(encoding="utf-8")
    with tempfile.TemporaryDirectory(prefix="hwd-canary-") as tmp:
        tmpdir = Path(tmp)
        (tmpdir / "canary.kicad_pcb").write_text(canary, encoding="utf-8")
        rules = dru_text.rstrip() + '\n(rule "hwd-canary"\n\t(constraint track_width (min 50mm)))\n'
        (tmpdir / "canary.kicad_dru").write_text(rules, encoding="utf-8")
        report = tmpdir / "drc.json"
        _run(["pcb", "drc", "--format", "json", "-o", str(report), str(tmpdir / "canary.kicad_pcb")])
        data = json.loads(report.read_text(encoding="utf-8"))
    return any(v.get("type") == "track_width" for v in data.get("violations", []))
