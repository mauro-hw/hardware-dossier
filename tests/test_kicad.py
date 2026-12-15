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


# ---- unlabelled nets ------------------------------------------------------------
AUTO_NET = '    <net code="3" name="{name}"><node ref="U1" pin="2"/><node ref="J1" pin="5"/>{extra}</net>\n  </nets>'


def with_auto_net(name: str, extra: str = "") -> str:
    return NETLIST.replace("  </nets>", AUTO_NET.format(name=name, extra=extra))


def lock_findings(root):
    return [f for f in findings(root) if f.code in ("lock", "upstream", "schema")]


def test_unlabelled_nets_are_keyed_by_their_first_pin():
    snap = kicad.schematic_snapshot(kicad.parse_netlist(with_auto_net("Net-(U1-Pad2)")))
    assert snap["nets"]["net@J1.5"] == ["J1.5", "U1.2"]
    assert "Net-(U1-Pad2)" not in snap["nets"]
    assert snap["nets"]["VBUS"] == ["J1.1", "R1.1", "U1.1"]  # labelled nets keep their name
    legacy = kicad.schematic_snapshot(kicad.parse_netlist(with_auto_net("Net-(U1-Pad2)")), fmt=1)
    assert "Net-(U1-Pad2)" in legacy["nets"]


def test_kicad_renaming_an_unlabelled_net_is_not_a_change(with_netlist, run):
    root, state = with_netlist
    state["xml"] = with_auto_net("Net-(U1-Pad2)")
    assert run(root, "approve", "schematic", "--by", "Mau").exit_code == 0
    state["xml"] = with_auto_net("/Regulator/Net-(U1-GND)")  # another KiCad version, a renamed pin…
    assert lock_findings(root) == []


def test_a_pin_added_to_an_unlabelled_net_is_one_change(with_netlist, run):
    root, state = with_netlist
    state["xml"] = with_auto_net("Net-(U1-Pad2)")
    assert run(root, "approve", "schematic", "--by", "Mau").exit_code == 0
    # C1.2 sorts before J1.5, so the net's key changes from net@J1.5 to net@C1.2
    state["xml"] = with_auto_net("Net-(C1-Pad2)", '<node ref="C1" pin="2"/>')
    [drift] = [f for f in findings(root, "lock")]
    net_lines = [line for line in drift.message.splitlines() if ".nets." in f".{line.strip()[2:]}"]
    assert net_lines == ["  ~ nets.net@J1.5: +C1.2"]


# ---- phases that depend on the one above ------------------------------------------------
def approve(run, root, phase, by="Mau"):
    res = run(root, "approve", phase, "--by", by)
    assert res.exit_code == 0, res.output
    return res.output


def test_reapproving_the_architecture_sends_the_schematic_back_to_review(with_netlist, run):
    root, _ = with_netlist
    approve(run, root, "architecture")
    approve(run, root, "schematic")
    assert lock_findings(root) == []

    edit(root / "architecture/architecture.yaml", "      - param: i_out\n        min: 150", "      - param: i_out\n        min: 200")
    assert run(root, "render").exit_code == 0
    out = approve(run, root, "architecture", by="Ana")
    assert "schematic phase was approved against the previous architecture" in out

    [stale] = lock_findings(root)
    assert (stale.severity, stale.code, stale.file) == ("error", "upstream", "reviews/schematic.lock.yaml")
    assert "to review again" in (root / "README.md").read_text()
    assert "with a different contract" in run(root, "diff", "schematic").output  # diff explains it too

    approve(run, root, "schematic")  # the person reviews it and approves it again
    assert lock_findings(root) == []
    assert "to review again" not in (root / "README.md").read_text()


def test_reapproving_the_same_architecture_contract_keeps_the_schematic(with_netlist, run):
    root, _ = with_netlist
    approve(run, root, "architecture")
    approve(run, root, "schematic")
    edit(root / "architecture/architecture.yaml", "name: 3.3 V regulator", "name: 3V3 regulator (LDO)")
    assert run(root, "render").exit_code == 0
    out = approve(run, root, "architecture", by="Ana")
    assert "previous architecture" not in out
    assert lock_findings(root) == []


def test_schematic_approved_before_the_architecture_is_a_warning(with_netlist, run):
    root, _ = with_netlist
    approve(run, root, "schematic")
    assert lock_findings(root) == []  # nothing approved above it: nothing to compare
    approve(run, root, "architecture")
    [w] = lock_findings(root)
    assert (w.severity, w.code) == ("warning", "upstream")


def test_locks_written_by_hwd_0_1_0_still_compare(with_netlist, run):
    import yaml

    from hwd import lock

    root, state = with_netlist
    state["xml"] = with_auto_net("Net-(U1-Pad2)")
    approve(run, root, "architecture")
    approve(run, root, "schematic")
    path = root / "reviews/schematic.lock.yaml"
    data = yaml.safe_load(path.read_text())
    del data["format"], data["upstream"]
    data["snapshot"] = kicad.schematic_snapshot(kicad.parse_netlist(state["xml"]), fmt=1)
    data["sha256"] = lock.digest(data["snapshot"])
    path.write_text(yaml.safe_dump(data, sort_keys=False, allow_unicode=True))

    found = lock_findings(root)
    assert [(f.severity, f.code) for f in found] == [("warning", "upstream")]  # legacy: no false drift
    approve(run, root, "schematic")  # re-approving upgrades the lock
    assert lock_findings(root) == []
    assert "format: 2" in path.read_text()


def test_lists_of_values_show_what_came_and_went():
    from hwd import lock

    lines = lock.diff({"nets": {"GND": ["C1.2", "C2.2", "U1.2"]}}, {"nets": {"GND": ["C1.2", "U1.2", "C9.2"]}})
    assert lines == ["  ~ nets.GND: +C9.2 −C2.2"]
