from hwd.check import run_checks
from hwd.model import Dossier

from conftest import edit


def lock_errors(root):
    return [f for f in run_checks(Dossier(root), use_kicad=False) if f.code == "lock"]


def test_approve_then_change_a_contract_shows_a_semantic_diff(dossier, run):
    res = run(dossier, "approve", "architecture", "--by", "Mau")
    assert res.exit_code == 0, res.output
    assert (dossier / "reviews/architecture.lock.yaml").exists()
    assert "| architecture | approved | Mau |" in (dossier / "README.md").read_text()
    assert lock_errors(dossier) == []

    edit(dossier / "architecture/architecture.yaml", "      - param: i_out\n        min: 150", "      - param: i_out\n        min: 200")
    found = lock_errors(dossier)
    assert len(found) == 1
    assert "blocks.ldo.contract.i_out.min: 150 → 200" in found[0].message


def test_prose_is_not_locked(dossier, run):
    assert run(dossier, "approve", "architecture", "--by", "Mau").exit_code == 0
    edit(dossier / "architecture/architecture.yaml", "name: 3.3 V regulator", "name: 3V3 regulator (LDO)")
    edit(dossier / "architecture/requirements.yaml", "why: MCU and sensors", "why: MCU, sensors and the ADC")
    assert lock_errors(dossier) == []


def test_reapproval_accepts_the_change_and_keeps_history(dossier, run):
    assert run(dossier, "approve", "architecture", "--by", "Mau").exit_code == 0
    edit(dossier / "architecture/architecture.yaml", "      - param: i_out\n        min: 150", "      - param: i_out\n        min: 200")
    assert "out of date" in run(dossier, "approve", "architecture", "--by", "Ana").output  # docs first
    assert run(dossier, "render").exit_code == 0
    res = run(dossier, "approve", "architecture", "--by", "Ana", "--record", "decisions/0001-ldo-vs-buck.md")
    assert res.exit_code == 0, res.output
    assert lock_errors(dossier) == []
    lock_text = (dossier / "reviews/architecture.lock.yaml").read_text()
    assert "approved_by: Ana" in lock_text and "approved_by: Mau" in lock_text


def test_agents_cannot_approve(dossier, run):
    res = run(dossier, "approve", "architecture", "--by", "Claude", env={"CLAUDECODE": "1"})
    assert res.exit_code == 3
    assert not (dossier / "reviews/architecture.lock.yaml").exists()


def test_codex_on_linux_is_detected(dossier, run):
    # Codex sets CODEX_SANDBOX only in the macOS sandbox; on Linux, these (seen with 0.177).
    for var in ("CODEX_THREAD_ID", "CODEX_TOOL_CALL_ID"):
        res = run(dossier, "approve", "architecture", "--by", "Codex", env={var: "0193f2a1"})
        assert res.exit_code == 3, var
    assert not (dossier / "reviews/architecture.lock.yaml").exists()


def test_approve_needs_a_terminal(dossier, run):
    # AI agents run commands without a terminal, whatever variables they set
    res = run(dossier, "approve", "architecture", "--by", "Mau", terminal=False)
    assert res.exit_code == 3
    assert "interactive terminal" in res.output
    assert not list((dossier / "reviews").glob("*.lock.yaml"))
    assert not list((dossier / "reviews").glob("*-architecture.md"))


def test_approve_asks_to_type_the_phase_name(dossier, run):
    res = run(dossier, "approve", "architecture", "--by", "Mau", answer="yes")
    assert res.exit_code == 1
    assert "You are about to approve the architecture phase as Mau." in res.output
    assert "This is its first approval." in res.output
    assert not (dossier / "reviews/architecture.lock.yaml").exists()
    res = run(dossier, "approve", "architecture", "--by", "Mau")
    assert res.exit_code == 0, res.output
    assert (dossier / "reviews/architecture.lock.yaml").exists()


def test_approve_shows_the_changes_it_is_about_to_lock(dossier, run):
    assert run(dossier, "approve", "architecture", "--by", "Mau").exit_code == 0
    edit(dossier / "architecture/architecture.yaml", "        max: 50\n", "        max: 80\n")
    assert run(dossier, "render").exit_code == 0
    res = run(dossier, "approve", "architecture", "--by", "Ana", answer="no")
    assert res.exit_code == 1
    assert "Changes since the last approval" in res.output
    assert "blocks.ldo.contract.noise.max: 50 → 80" in res.output


def test_open_issues_block_approval(dossier, run):
    edit(dossier / "architecture/architecture.yaml", "open_issues: []",
         "open_issues:\n  - id: ISSUE-01\n    title: Thermal margin\n    decision: null")
    assert run(dossier, "render").exit_code == 0
    assert run(dossier, "approve", "architecture", "--by", "Mau").exit_code == 1
    assert run(dossier, "approve", "architecture", "--by", "Mau", "--allow-open-issues").exit_code == 0


def test_errors_block_approval(dossier, run):
    edit(dossier / "architecture/architecture.yaml", "source: part:EX-LDO1#dropout", "source: R9")
    assert run(dossier, "approve", "architecture", "--by", "Mau").exit_code == 1


def test_tampered_lock_is_detected(dossier, run):
    assert run(dossier, "approve", "architecture", "--by", "Mau").exit_code == 0
    edit(dossier / "reviews/architecture.lock.yaml", "        min: 150", "        min: 200")
    assert any("sha256" in f.message for f in lock_errors(dossier))


def test_diff_command(dossier, run):
    assert run(dossier, "approve", "architecture", "--by", "Mau").exit_code == 0
    assert "No changes" in run(dossier, "diff").output
    edit(dossier / "architecture/requirements.yaml", "value: USB 2.0 VBUS, 4.75–5.25 V", "value: USB-C, 5 V")
    assert "requirements.R1.value" in run(dossier, "diff", "architecture").output
