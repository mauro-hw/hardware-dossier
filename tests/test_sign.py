"""Signatures: people.yaml, `hwd sign` (author), `hwd approve` with signatures (reviewer), and `hwd check`."""

import shutil
from datetime import date
import subprocess
from pathlib import Path

import pytest

from hwd.check import run_checks
from hwd.hook import evaluate
from hwd.model import Dossier, parse_yaml

from conftest import edit

pytestmark = pytest.mark.skipif(shutil.which("ssh-keygen") is None, reason="needs ssh-keygen")

LOCK = "reviews/architecture.lock.yaml"


class People:
    """Keys for test people, and a way to act as one of them at a terminal (passphrase given via SSH_ASKPASS)."""

    def __init__(self, tmp: Path, monkeypatch, run):
        self.tmp, self.mp, self._run = tmp, monkeypatch, run
        askpass = tmp / "askpass"
        askpass.write_text('#!/bin/sh\necho "$HWD_TEST_PASSPHRASE"\n')
        askpass.chmod(0o755)
        monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp / "config"))
        monkeypatch.setenv("SSH_ASKPASS", str(askpass))
        monkeypatch.setenv("SSH_ASKPASS_REQUIRE", "force")
        monkeypatch.delenv("HWD_TRUSTED_KEYS", raising=False)
        self.keys: dict[str, Path] = {}

    def key(self, who: str, passphrase: str | None = None) -> Path:
        if who not in self.keys:
            path = self.tmp / "keys" / who
            path.parent.mkdir(exist_ok=True)
            subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", passphrase if passphrase is not None else
                            f"pw-{who}", "-C", who, "-f", str(path)], check=True)
            self.keys[who] = path
        return self.keys[who]

    def be(self, who: str, passphrase: str | None = None) -> None:
        self.mp.setenv("HWD_SIGNING_KEY", str(self.key(who)))
        self.mp.setenv("HWD_TEST_PASSPHRASE", passphrase or f"pw-{who}")

    def run(self, who: str, root: Path, *args: str, **kw):
        self.be(who, kw.pop("passphrase", None))
        return self._run(root, *args, **kw)

    def pub(self, who: str) -> str:
        return self.key(who).with_name(who + ".pub").read_text().strip()

    def fp(self, who: str) -> str:
        out = subprocess.run(["ssh-keygen", "-l", "-f", str(self.key(who))], capture_output=True, text=True, check=True)
        return out.stdout.split()[1]


@pytest.fixture
def people(tmp_path, monkeypatch, run):
    return People(tmp_path, monkeypatch, run)


@pytest.fixture
def team(dossier, people):
    """The example dossier with signatures: mau is its owner, ana may sign too."""
    assert people.run("mau", dossier, "people", "init", "--id", "mau", "--name", "Mau").exit_code == 0
    people.key("ana")
    res = people.run("mau", dossier, "people", "add", "--id", "ana", "--name", "Ana", "--key", people.pub("ana"))
    assert res.exit_code == 0, res.output
    return dossier


def errors(root, code="signature"):
    return [f for f in run_checks(Dossier(root), use_kicad=False) if f.code == code and f.severity == "error"]


def close_architecture(people, root, author="mau", reviewer="ana"):
    """The author signs, the reviewer writes the record and approves."""
    res = people.run(author, root, "sign", "architecture")
    assert res.exit_code == 0, res.output
    record = root / "reviews" / f"{date.today().isoformat()}-architecture.md"
    if not record.exists():
        first = people.run(reviewer, root, "approve", "architecture")
        assert first.exit_code == 1 and "Write your review there" in first.output, first.output
    record.write_text(record.read_text() + "Checked the LDO dropout against R2.\n")
    res = people.run(reviewer, root, "approve", "architecture")
    assert res.exit_code == 0, res.output
    return record


def test_people_init_makes_a_signed_people_list(dossier, people):
    res = people.run("mau", dossier, "people", "init", "--id", "mau", "--name", "Mau")
    assert res.exit_code == 0, res.output
    data = parse_yaml((dossier / "people.yaml").read_text())
    assert data["owners"] == ["mau"] and data["people"][0]["id"] == "mau"
    assert data["signature"]["by"] == "mau" and data["signature"]["key"] == people.fp("mau")
    assert errors(dossier) == []
    whoami = people.run("mau", dossier, "whoami")
    assert "you are mau (Mau), owner" in whoami.output


def test_keys_without_a_passphrase_are_refused(dossier, people):
    people.key("lazy", passphrase="")
    res = people.run("lazy", dossier, "people", "init", "--id", "lazy", "--name", "Lazy", passphrase="")
    assert res.exit_code == 2 and "no passphrase" in res.output
    assert not (dossier / "people.yaml").exists()


def test_a_wrong_passphrase_signs_nothing(dossier, people):
    res = people.run("mau", dossier, "people", "init", "--id", "mau", "--name", "Mau", passphrase="nope")
    assert res.exit_code == 1 and "Not signed: incorrect passphrase" in res.output
    assert not (dossier / "people.yaml").exists()


def test_author_signs_and_reviewer_approves(team, people):
    record = close_architecture(people, team)
    lk = parse_yaml((team / LOCK).read_text())
    assert lk["approved_by"] == "ana"
    assert [(s["role"], s["by"]) for s in lk["signatures"]] == [("author", "mau"), ("reviewer", "ana")]
    assert lk["signatures"][1]["signed"]["record"] == f"reviews/{record.name}"
    assert errors(team) == [] and errors(team, "lock") == []


def test_approve_needs_an_author_signature_of_this_design(team, people):
    res = people.run("ana", team, "approve", "architecture")
    assert res.exit_code == 1 and "No author has signed" in res.output
    assert people.run("mau", team, "sign", "architecture").exit_code == 0
    edit(team / "architecture/architecture.yaml", "      - param: i_out\n        min: 150",
         "      - param: i_out\n        min: 200")
    assert people.run("mau", team, "render").exit_code == 0
    res = people.run("ana", team, "approve", "architecture")
    assert res.exit_code == 1 and "No author has signed" in res.output  # signed before the change
    assert not (team / LOCK).exists()


def test_self_review_follows_the_owner_policy(team, people):
    close_architecture(people, team, author="mau", reviewer="mau")  # allowed by default
    assert errors(team) == []

    edit(team / "people.yaml", "self_review: true", "self_review: false")
    assert people.run("mau", team, "people", "sign").exit_code == 0
    edit(team / "architecture/architecture.yaml", "      - param: i_out\n        min: 150",
         "      - param: i_out\n        min: 200")
    assert people.run("mau", team, "render").exit_code == 0
    assert people.run("mau", team, "sign", "architecture").exit_code == 0
    res = people.run("mau", team, "approve", "architecture")
    assert res.exit_code == 1 and "does not allow reviewing your own work" in res.output


def test_by_must_match_the_key(team, people):
    assert people.run("mau", team, "sign", "architecture").exit_code == 0
    res = people.run("ana", team, "approve", "architecture", "--by", "mau")
    assert res.exit_code == 2 and "Your key is ana's" in res.output


def test_someone_not_in_people_cannot_sign(team, people):
    people.key("eve")
    res = people.run("eve", team, "sign", "architecture")
    assert res.exit_code == 2 and "is not in people.yaml" in res.output


def test_only_an_owner_adds_people(team, people):
    people.key("eve")
    res = people.run("ana", team, "people", "add", "--id", "eve", "--name", "Eve", "--key", people.pub("eve"))
    assert res.exit_code == 2 and "only an owner signs it" in res.output


def test_check_finds_an_edited_people_list(team, people):
    edit(team / "people.yaml", "name: Ana", "name: Ana B.")
    assert [f.message for f in errors(team)] == [
        "people.yaml changed after mau signed it on " + parse_yaml((team / "people.yaml").read_text())["signature"]["date"]
        + ": an owner signs it again with `hwd people sign`."]


def test_check_finds_a_people_list_signed_by_someone_else(team, people, monkeypatch):
    """Someone rewrites people.yaml with their own key as owner: a machine that pins the owner notices."""
    monkeypatch.setenv("HWD_TRUSTED_KEYS", people.fp("mau"))
    assert errors(team) == []
    (team / "people.yaml").unlink()
    assert people.run("eve", team, "people", "init", "--id", "mau", "--name", "Mau").exit_code == 0
    monkeypatch.setenv("HWD_SIGNING_KEY", str(people.key("ana")))  # checked from ana's machine
    found = errors(team)
    assert len(found) == 1 and "a key this machine does not trust" in found[0].message
    monkeypatch.delenv("HWD_TRUSTED_KEYS")
    found = [f for f in run_checks(Dossier(team), use_kicad=False) if f.code == "signature"]
    assert [f.severity for f in found] == ["warning"]  # nothing pinned: it can only warn


def test_check_finds_tampering_with_a_signed_lock(team, people):
    record = close_architecture(people, team)
    record.write_text(record.read_text() + "Added later.\n")
    assert any("changed after ana signed it" in f.message for f in errors(team))
    record.write_text(record.read_text().replace("Added later.\n", ""))
    assert errors(team) == []

    lock = team / LOCK
    edit(lock, "approved_by: ana", "approved_by: mau")
    assert errors(team)


def test_an_unsigned_lock_is_an_error_once_the_dossier_uses_signatures(dossier, people, run):
    assert run(dossier, "approve", "architecture", "--by", "Mau").exit_code == 0
    assert people.run("mau", dossier, "people", "init", "--id", "mau", "--name", "Mau").exit_code == 0
    found = errors(dossier)
    assert len(found) == 1 and "approved without signatures" in found[0].message
    # approving it again with signatures settles it
    record = close_architecture(people, dossier, author="mau", reviewer="mau")
    assert record.exists() and errors(dossier) == []


def test_agents_cannot_sign(team, people):
    res = people.run("mau", team, "sign", "architecture", env={"CODEX_THREAD_ID": "0193f2a1"})
    assert res.exit_code == 3
    res = people.run("mau", team, "sign", "architecture", terminal=False)
    assert res.exit_code == 3
    assert not (team / "reviews/architecture.authors.yaml").exists()


def test_the_hook_keeps_agents_away_from_signatures(team):
    def bash(cmd):
        return evaluate({"tool_name": "Bash", "tool_input": {"command": cmd}, "cwd": str(team)})

    def write(path):
        return evaluate({"tool_name": "Write", "tool_input": {"file_path": str(team / path), "content": "x: 1\n"},
                         "cwd": str(team)})

    for cmd in ("hwd sign architecture", "hwd -C . people add --id x", "hwd key new", "hwd key trust SHA256:x"):
        assert bash(cmd), cmd
    assert bash("hwd key show") is None and bash("hwd whoami") is None
    assert bash("echo x >> people.yaml") and bash("rm reviews/architecture.authors.yaml")
    assert write("people.yaml") and write("reviews/architecture.authors.yaml")
