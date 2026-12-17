"""`hwd sheets`: the architecture's block diagram as the root sheet of the KiCad schematic."""

import json
import re
import shutil
import subprocess

import pytest

from hwd.check import run_checks
from hwd.model import Dossier
from hwd.sheets import parse

from conftest import edit

ROOT = """(kicad_sch
	(version 20250114)
	(generator "eeschema")
	(generator_version "9.0")
	(uuid "6b1f2c3a-5d4e-4f60-9a71-2b8c9d0e1f23")
	(paper "A4")
	(lib_symbols)
	(sheet_instances
		(path "/"
			(page "1")
		)
	)
)
"""


@pytest.fixture
def board(dossier):
    """The example with an empty KiCad project, directly in cad/."""
    (dossier / "cad").mkdir(exist_ok=True)
    (dossier / "cad/usb-ldo.kicad_pro").write_text("{}\n")
    (dossier / "cad/usb-ldo.kicad_sch").write_text(ROOT)
    return dossier


def sheets_in(root_file):
    out = {}
    for s in parse(root_file.read_text()).all("sheet"):
        out[s.prop("Sheetname")] = {"at": s.first("at").nums(), "size": s.first("size").nums(),
                                    "file": s.prop("Sheetfile"), "pins": [p.items[1] for p in s.all("pin")]}
    return out


def labels_in(path, kind="label"):
    return [n.items[1] for n in parse(path.read_text()).all(kind)]


def sheet_findings(root):
    return [f for f in run_checks(Dossier(root), use_kicad=False) if f.code == "sheets"]


def test_sheets_draws_the_blocks_and_the_external_ports(board, run):
    res = run(board, "sheets")
    assert res.exit_code == 0, res.output
    sheets = sheets_in(board / "cad/usb-ldo.kicad_sch")
    assert sheets["ldo"]["pins"] == ["VIN", "VOUT"] and sheets["ldo"]["file"] == "ldo.kicad_sch"
    assert sheets["external_ports"]["pins"] == ["VBUS", "GND"]
    # each pin carries its net: the connector's VBUS reaches the regulator's input
    assert sorted(labels_in(board / "cad/usb-ldo.kicad_sch")) == ["+3V3", "GND", "VBUS", "VBUS"]
    assert labels_in(board / "cad/ldo.kicad_sch", "hierarchical_label") == ["VIN", "VOUT"]
    assert labels_in(board / "cad/external_ports.kicad_sch", "hierarchical_label") == ["VBUS", "GND"]
    assert "board_ports.usb" in res.output  # a whole connector is not a pin: reported, not drawn


def test_a_second_run_adds_nothing(board, run):
    assert run(board, "sheets").exit_code == 0
    before = {p.name: p.read_text() for p in (board / "cad").glob("*.kicad_sch")}
    res = run(board, "sheets")
    assert "nothing to add" in res.output
    assert {p.name: p.read_text() for p in (board / "cad").glob("*.kicad_sch")} == before
    assert sheet_findings(board) == []


def test_dry_run_writes_nothing(board, run):
    res = run(board, "sheets", "--dry-run")
    assert "Sheet ldo added" in res.output and "Nothing written" in res.output
    assert (board / "cad/usb-ldo.kicad_sch").read_text() == ROOT
    assert not (board / "cad/ldo.kicad_sch").exists()


def test_what_a_person_moved_stays_and_only_what_is_new_is_added(board, run):
    assert run(board, "sheets").exit_code == 0
    root = board / "cad/usb-ldo.kicad_sch"
    text = root.read_text()
    node = next(s for s in parse(text).all("sheet") if s.prop("Sheetname") == "ldo")
    x, y = node.first("at").nums()[:2]
    moved = re.sub(r"\(at ([\d.]+) ([\d.]+)( [\d.]+)?\)",
                   lambda m: f"(at {float(m[1]) + 50.8:.2f} {float(m[2]) + 25.4:.2f}{m[3] or ''})",
                   text[node.start:node.end])
    root.write_text(text[:node.start] + moved + text[node.end:])
    arch = board / "architecture/architecture.yaml"
    edit(arch, "      - {id: vout, direction: out, net: +3V3}\n",
         "      - {id: vout, direction: out, net: +3V3}\n      - {id: gnd, direction: power, net: GND}\n")
    assert [f.message.split(":")[0] for f in sheet_findings(board)] == [
        "The root schematic lacks what the architecture added"]

    res = run(board, "sheets")
    assert res.exit_code == 0, res.output
    sheets = sheets_in(root)
    assert sheets["ldo"]["at"] == pytest.approx([x + 50.8, y + 25.4])  # where the person left it
    assert sheets["ldo"]["pins"] == ["VIN", "VOUT", "GND"]
    assert labels_in(board / "cad/ldo.kicad_sch", "hierarchical_label") == ["VIN", "VOUT", "GND"]
    assert "Pin GND added to sheet ldo" in res.output and "Sheet " not in res.output
    assert sheet_findings(board) == []


def test_what_the_architecture_no_longer_has_is_reported_not_removed(board, run):
    assert run(board, "sheets").exit_code == 0
    edit(board / "architecture/architecture.yaml", "      - {id: vout, direction: out, net: +3V3}\n", "")
    found = sheet_findings(board)
    assert [f.severity for f in found] == ["warning"]
    assert "Pin VOUT of sheet ldo is not a port" in found[0].message
    res = run(board, "sheets")
    assert "left as it is" in res.output
    assert "VOUT" in sheets_in(board / "cad/usb-ldo.kicad_sch")["ldo"]["pins"]


def test_instances_get_a_sheet_each_and_pair_by_instance(board, run):
    arch = board / "architecture/architecture.yaml"
    arch.write_text(arch.read_text().replace("\nsystem:\n", """\n  - id: chan
    name: Channel
    instances: [I, Q]
    ports:
      - {id: out, direction: out}
    contract:
      - {param: gain, value: 10, origin: proposed, derivation: test}
  - id: filt
    name: Filter
    instances: [I, Q]
    ports:
      - {id: in, direction: in}
      - {id: ref, direction: in, from: ldo.vout}
    contract:
      - {param: fc, value: 5, origin: proposed, derivation: test}
system:
""", 1).replace("connections:\n", 'connections:\n  - {from: "chan[x].out", to: "filt[x].in"}\n', 1))
    res = run(board, "sheets")
    assert res.exit_code == 0, res.output
    sheets = sheets_in(board / "cad/usb-ldo.kicad_sch")
    assert sheets["chan_I"]["file"] == sheets["chan_Q"]["file"] == "chan.kicad_sch"
    labels = labels_in(board / "cad/usb-ldo.kicad_sch")
    assert labels.count("CHAN_I_OUT") == 2 and labels.count("CHAN_Q_OUT") == 2  # I to I, Q to Q
    assert labels.count("+3V3") == 3  # the regulator's output, and each filter's reference
    # the filters read what the channels drive: they sit to their right
    assert sheets["filt_I"]["at"][0] > sheets["chan_I"]["at"][0]


def test_kicad_open_on_a_file_stops_it(board, run):
    (board / "cad/~usb-ldo.kicad_sch.lck").write_text("{}")
    res = run(board, "sheets")
    assert res.exit_code == 1 and "Close these in KiCad" in res.output
    assert (board / "cad/usb-ldo.kicad_sch").read_text() == ROOT


def test_without_a_kicad_project_it_says_so(dossier, run):
    res = run(dossier, "sheets")
    assert res.exit_code == 2 and "No KiCad project" in res.output


@pytest.mark.skipif(shutil.which("kicad-cli") is None, reason="needs kicad-cli")
def test_kicad_reads_the_hierarchy(board, run, tmp_path):
    assert run(board, "sheets").exit_code == 0
    cad = board / "cad"
    net = tmp_path / "net.xml"
    subprocess.run(["kicad-cli", "sch", "export", "netlist", "--format", "kicadxml", "-o", str(net),
                    "usb-ldo.kicad_sch"], cwd=cad, check=True, capture_output=True)
    assert re.findall(r'<sheet number="\d+" name="([^"]+)"', net.read_text()) == ["/", "/external_ports/", "/ldo/"]
    erc = tmp_path / "erc.json"
    subprocess.run(["kicad-cli", "sch", "erc", "--format", "json", "--severity-all", "-o", str(erc),
                    "usb-ldo.kicad_sch"], cwd=cad, capture_output=True, check=False)
    kinds = {v["type"] for s in json.loads(erc.read_text())["sheets"] for v in s["violations"]}
    # the sheets are empty, so their nets reach no component pin yet: that is all ERC may say
    assert kinds <= {"label_dangling", "isolated_pin_label"}, kinds
