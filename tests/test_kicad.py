import shutil
from pathlib import Path

import pytest

from hwd import dfm, kicad
from hwd.check import run_checks
from hwd.model import Dossier

from conftest import edit

NETLIST = """<?xml version="1.0" encoding="UTF-8"?>
<export version="E">
  <design><sheet number="1" name="/" tstamps="/"/><sheet number="2" name="/Regulator/" tstamps="/x/"/></design>
  <components>
    <comp ref="U1"><value>EX-LDO1</value><footprint>Package_TO_SOT_SMD:SOT-23</footprint>
      <fields><field name="MPN">EX-LDO1</field><field name="Manufacturer">Example Semiconductors</field></fields>
      <property name="Sheetname" value="Regulator"/><sheetpath names="/Regulator/" tstamps="/x/"/></comp>
    <comp ref="R1"><value>0</value><footprint>Resistor_SMD:R_0603</footprint>
      <fields><field name="MPN">RC0603JR-070RL</field></fields>
      <property name="dnp"/><sheetpath names="/Regulator/" tstamps="/x/"/></comp>
    <comp ref="J1"><value>USB_B_Micro</value><footprint>Connector_USB:USB_Micro-B</footprint>
      <fields/><sheetpath names="/" tstamps="/"/></comp>
  </components>
  <nets>
    <net code="1" name="VBUS"><node ref="J1" pin="1"/><node ref="U1" pin="1"/><node ref="R1" pin="1"/></net>
    <net code="2" name="+3V3"><node ref="U1" pin="3"/><node ref="R1" pin="2"/></net>
  </nets>
</export>
"""


def test_parse_netlist():
    net = kicad.parse_netlist(NETLIST)
    assert net["components"]["R1"]["dnp"] is True
    assert net["components"]["U1"]["mpn"] == "EX-LDO1"
    assert net["nets"]["+3V3"] == ["R1.2", "U1.3"]
    assert "/Regulator/" in net["sheets"]


@pytest.fixture
def with_netlist(dossier, monkeypatch):
    state = {"xml": NETLIST}
    sch = dossier / "cad/usb-ldo/usb-ldo.kicad_sch"
    sch.write_text("(kicad_sch)")
    monkeypatch.setattr(kicad, "cli", lambda: "kicad-cli")
    monkeypatch.setattr(kicad, "read_schematic", lambda path: kicad.parse_netlist(state["xml"]))
    monkeypatch.setattr(kicad, "verify_rules", lambda text: True)
    return dossier, state


def findings(root, code=None):
    return [f for f in run_checks(Dossier(root)) if code is None or f.code == code]


def test_options_are_checked_against_the_schematic(with_netlist):
    root, _ = with_netlist
    opt = root / "options/options.yaml"
    edit(opt, "    state: planned\n    parts: []", "    state: in_schematic\n    parts:\n      - {ref: R1, default: dnp}\n      - {ref: R9, default: dnp}")
    found = findings(root, "option")
    assert [f.message for f in found] == ["OPT-01: R9 is not in the schematic."]
    edit(opt, "{ref: R1, default: dnp}", "{ref: R1, default: fitted}")
    assert any("should be 'fitted'" in f.message for f in findings(root, "option"))


def test_board_port_refdes_and_sheets(with_netlist):
    root, _ = with_netlist
    edit(root / "architecture/architecture.yaml", "    name: 3.3 V regulator\n", "    name: 3.3 V regulator\n    sheet: Regulator\n")
    assert run_checks_errors(root) == []
    edit(root / "architecture/architecture.yaml", "    refdes: J1", "    refdes: J7")
    assert any(f.code == "kicad" and "J7" in f.message for f in findings(root))


def run_checks_errors(root):
    return [f for f in findings(root) if f.severity == "error" and f.code != "render"]


def test_missing_mpn_and_on_board_parts(with_netlist):
    root, _ = with_netlist
    found = findings(root, "bom")
    assert any("J1" in f.message for f in found)  # J1 has no MPN


def test_schematic_lock_reports_value_changes(with_netlist, run):
    root, state = with_netlist
    res = run(root, "approve", "schematic", "--by", "Mau")
    assert res.exit_code == 0, res.output
    state["xml"] = NETLIST.replace("<value>0</value>", "<value>10</value>")
    lock = [f for f in findings(root, "lock")]
    assert lock and "components.R1.value: 0 → 10" in lock[0].message


needs_kicad = pytest.mark.skipif(not shutil.which("kicad-cli"), reason="kicad-cli not installed")


@needs_kicad
def test_generated_rules_load_in_kicad(dossier):
    d = Dossier(dossier)
    text = dfm.generate(d.fab_profile.data, d.fab_profile.path.read_bytes(), d.fab_profile.rel)
    assert kicad.verify_rules(text) is True
    broken = text.replace("(min 0.15mm)", "(minn 0.15mm)", 1)
    assert kicad.verify_rules(broken) is False


DEMO = Path("/usr/share/kicad/demos/ecc83/ecc83-pp.kicad_sch")


@needs_kicad
@pytest.mark.skipif(not DEMO.exists(), reason="KiCad demos not installed")
def test_real_netlist_export(tmp_path):
    shutil.copytree(DEMO.parent, tmp_path / "ecc83")
    net = kicad.read_schematic(tmp_path / "ecc83" / DEMO.name)
    assert len(net["components"]) > 5 and net["nets"]
