import shutil
from pathlib import Path

import pytest
from click.testing import CliRunner

from hwd.lock import AGENT_ENV as AGENT_VARS

EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "usb-ldo"
AGENT_ENV = {var: None for var in AGENT_VARS}


@pytest.fixture
def dossier(tmp_path: Path) -> Path:
    """A fresh copy of the example dossier."""
    target = tmp_path / "usb-ldo"
    shutil.copytree(EXAMPLE, target)
    return target


@pytest.fixture
def run(monkeypatch):
    """Run hwd as a person would: agent variables removed, at a terminal, and `hwd approve <phase>`
    answered by typing the phase name. `terminal=False` or `answer=` change that."""
    import hwd.cli

    for var in AGENT_ENV:
        monkeypatch.delenv(var, raising=False)

    def _run(root: Path, *args: str, env: dict | None = None, terminal: bool = True, answer: str | None = None):
        monkeypatch.setattr(hwd.cli, "_interactive", lambda: terminal)
        if answer is None and args[:1] == ("approve",):
            answer = args[1]
        return CliRunner(env={**AGENT_ENV, **(env or {})}).invoke(
            hwd.cli.main, ["-C", str(root), *args], input=None if answer is None else answer + "\n",
            catch_exceptions=False)

    return _run


def edit(path: Path, old: str, new: str) -> None:
    text = path.read_text(encoding="utf-8")
    assert text.count(old) == 1, old
    path.write_text(text.replace(old, new), encoding="utf-8")
