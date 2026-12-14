"""KiCad adapter: everything that reads KiCad files goes through kicad-cli (KiCad 9 or later)."""

from __future__ import annotations

import json
import os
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


def schematic_snapshot(netlist: dict) -> dict:
    """What a schematic approval locks: parts, values, MPN, population and connectivity. Not the drawing."""
    comps = {
        ref: {k: c[k] for k in ("value", "footprint", "mpn", "manufacturer", "dnp")}
        for ref, c in sorted(netlist["components"].items())
    }
    nets = {name: nodes for name, nodes in sorted(netlist["nets"].items()) if len(nodes) > 0}
    return {"components": comps, "nets": nets}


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
