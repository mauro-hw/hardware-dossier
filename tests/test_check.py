from hwd.check import run_checks
from hwd.model import Dossier

from conftest import edit


def errors(root):
    return [f for f in run_checks(Dossier(root), use_kicad=False) if f.severity == "error"]


def test_example_is_clean(dossier):
    assert errors(dossier) == []


def test_unknown_reference_is_an_error_with_line(dossier):
    edit(dossier / "architecture/architecture.yaml", "source: part:EX-LDO1#dropout", "source: part:EX-LDO1#nope")
    found = [f for f in errors(dossier) if f.code == "ref"]
    assert len(found) == 1
    assert "part:EX-LDO1#nope" in found[0].message
    assert found[0].file == "architecture/architecture.yaml" and found[0].line > 1


def test_schema_catches_a_typo_in_a_contract_key(dossier):
    edit(dossier / "architecture/architecture.yaml", "      - param: i_out\n        min: 150", "      - param: i_out\n        mni: 150")
    assert any(f.code == "schema" and "mni" in f.message for f in errors(dossier))


def test_min_greater_than_max(dossier):
    edit(dossier / "architecture/architecture.yaml", "        max: 5.25", "        max: 4.5")
    assert any(f.code == "contract" for f in errors(dossier))


def test_uncovered_requirement_is_a_warning(dossier):
    edit(dossier / "architecture/architecture.yaml", "requirements: [R2, R3]", "requirements: [R2]")
    found = [f for f in run_checks(Dossier(dossier), use_kicad=False) if f.code == "coverage"]
    assert found and found[0].severity == "warning" and "R3" in found[0].message


def test_stale_generated_block(dossier):
    edit(dossier / "architecture/requirements.yaml", "value: 3.3 V ±3 %, up to 150 mA", "value: 3.3 V ±3 %, up to 200 mA")
    assert any(f.code == "render" for f in errors(dossier))


def test_lifecycle_not_active_warns(dossier):
    edit(dossier / "parts/EX-LDO1.yaml", "  status: active", "  status: nrnd")
    found = [f for f in run_checks(Dossier(dossier), use_kicad=False) if f.code == "lifecycle"]
    assert found and found[0].severity == "warning"


def test_decision_number_must_match_id(dossier):
    (dossier / "decisions/0001-ldo-vs-buck.md").rename(dossier / "decisions/0002-ldo-vs-buck.md")
    assert any(f.code == "decision" for f in errors(dossier))


def test_spanish_messages(dossier):
    edit(dossier / "dossier.yaml", "language: en", "language: es")
    edit(dossier / "architecture/architecture.yaml", "source: part:EX-LDO1#dropout", "source: R9")
    assert any("Referencia desconocida" in f.message for f in errors(dossier))


def test_rules_that_kicad_cannot_check_say_so(dossier, monkeypatch):
    # e.g. KiCad 9 could not open the canary board saved by KiCad 10: say that, not "netlist"
    from hwd import kicad

    def fail(_rules):
        raise kicad.KicadError("Failed to load board")

    monkeypatch.setattr(kicad, "cli", lambda: "kicad-cli")
    monkeypatch.setattr(kicad, "verify_rules", fail)
    found = [f for f in run_checks(Dossier(dossier)) if f.code == "dfm" and f.severity == "warning"]
    assert [f.message for f in found] == ["Could not check that KiCad loads these rules: Failed to load board"]
