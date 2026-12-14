import shutil
from pathlib import Path

import pytest
from click.testing import CliRunner

EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "usb-ldo"
AGENT_ENV = {"CLAUDECODE": None, "AI_AGENT": None, "CURSOR_AGENT": None, "CODEX_SANDBOX": None, "GEMINI_CLI": None}


@pytest.fixture
def dossier(tmp_path: Path) -> Path:
    """A fresh copy of the example dossier."""
    target = tmp_path / "usb-ldo"
    shutil.copytree(EXAMPLE, target)
    return target


@pytest.fixture
def run(monkeypatch):
    """Run hwd as a person would (agent variables removed)."""
    for var in AGENT_ENV:
        monkeypatch.delenv(var, raising=False)

    def _run(root: Path, *args: str, env: dict | None = None):
        from hwd.cli import main

        return CliRunner(env={**AGENT_ENV, **(env or {})}).invoke(main, ["-C", str(root), *args], catch_exceptions=False)

    return _run


def edit(path: Path, old: str, new: str) -> None:
    text = path.read_text(encoding="utf-8")
    assert text.count(old) == 1, old
    path.write_text(text.replace(old, new), encoding="utf-8")
