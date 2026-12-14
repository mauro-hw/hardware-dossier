import io
import json

from hwd.hook import evaluate, main_claude


def payload(root, tool, **tool_input):
    return {"tool_name": tool, "tool_input": tool_input, "cwd": str(root)}


def approve(run, root):
    res = run(root, "approve", "architecture", "--by", "Mau")
    assert res.exit_code == 0, res.output


def test_edit_to_an_approved_contract_is_denied(dossier, run):
    approve(run, dossier)
    reason = evaluate(payload(dossier, "Edit", file_path=str(dossier / "architecture/architecture.yaml"),
                              old_string="        max: 50\n", new_string="        max: 80\n"))
    assert reason and "blocks.ldo.contract.noise.max: 50 → 80" in reason


def test_edit_to_prose_is_allowed(dossier, run):
    approve(run, dossier)
    assert evaluate(payload(dossier, "Edit", file_path=str(dossier / "architecture/architecture.yaml"),
                            old_string="name: 3.3 V regulator", new_string="name: Regulator")) is None


def test_contracts_are_free_before_approval(dossier):
    assert evaluate(payload(dossier, "Edit", file_path=str(dossier / "architecture/architecture.yaml"),
                            old_string="        max: 50\n", new_string="        max: 80\n")) is None


def test_write_of_a_whole_file_is_checked_too(dossier, run):
    approve(run, dossier)
    path = dossier / "architecture/requirements.yaml"
    content = path.read_text().replace("up to 150 mA", "up to 300 mA")
    assert evaluate(payload(dossier, "Write", file_path=str(path), content=content))


def test_generated_block_is_protected(dossier):
    readme = dossier / "README.md"
    assert evaluate(payload(dossier, "Edit", file_path=str(readme),
                            old_string="| R1 | Input |", new_string="| R1 | Entrada |"))
    assert evaluate(payload(dossier, "Edit", file_path=str(readme),
                            old_string="A deliberately small dossier", new_string="A small dossier")) is None


def test_generated_rules_are_protected(dossier):
    dru = dossier / "cad/usb-ldo/usb-ldo.kicad_dru"
    assert evaluate(payload(dossier, "Edit", file_path=str(dru), old_string="0.15mm", new_string="0.1mm", replace_all=True))


def test_lock_files_and_approve_are_off_limits(dossier, run):
    approve(run, dossier)
    lock = dossier / "reviews/architecture.lock.yaml"
    assert evaluate(payload(dossier, "Edit", file_path=str(lock), old_string="Mau", new_string="Claude"))
    assert evaluate(payload(dossier, "Bash", command="hwd approve architecture --by Claude"))
    assert evaluate(payload(dossier, "Bash", command="cd x && hwd approve schematic --by Claude"))
    assert evaluate(payload(dossier, "Bash", command="sed -i s/Mau/X/ reviews/architecture.lock.yaml"))
    assert evaluate(payload(dossier, "Bash", command="hwd check && hwd render")) is None


def test_outside_a_dossier_everything_is_allowed(tmp_path):
    f = tmp_path / "notes.md"
    f.write_text("hello")
    assert evaluate(payload(tmp_path, "Edit", file_path=str(f), old_string="hello", new_string="bye")) is None


def test_hook_output_format(dossier, run, capsys):
    approve(run, dossier)
    data = payload(dossier, "Edit", file_path=str(dossier / "architecture/architecture.yaml"),
                   old_string="        max: 50\n", new_string="        max: 80\n")
    assert main_claude(io.StringIO(json.dumps(data))) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["hookSpecificOutput"]["permissionDecision"] == "deny"
    assert main_claude(io.StringIO("not json")) == 0
