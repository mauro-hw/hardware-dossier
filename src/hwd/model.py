"""Loading a dossier from disk: layout, YAML documents (with line numbers) and Markdown records."""

from __future__ import annotations

import hashlib
import os
import re
from dataclasses import dataclass, field
from functools import cached_property
from pathlib import Path
from typing import Any

import yaml

CONFIG_FILE = "dossier.yaml"

# Standard layout. dossier.yaml may override any entry under "paths".
LAYOUT: dict[str, str] = {
    "requirements": "architecture/requirements.yaml",
    "architecture": "architecture/architecture.yaml",
    "decisions": "decisions",
    "options": "options/options.yaml",
    "parts": "parts",
    "dfm_profile": "dfm/fab-profile.yaml",
    "dfm_generated": "dfm/generated",
    "measurements": "measurements",
    "reviews": "reviews",
    "releases": "releases",
    "cad": "cad",
    "docs": "docs",
    "agents": "AGENTS.md",
    "people": "people.yaml",
}

# Folders never scanned for Markdown with generated blocks.
SKIP_DIRS = {".git", "out", "node_modules", ".venv", "venv", "__pycache__"}


class _Loader(yaml.SafeLoader):
    """SafeLoader that keeps dates as strings (JSON Schema has no date type)."""


_Loader.yaml_implicit_resolvers = {
    key: [r for r in resolvers if r[0] != "tag:yaml.org,2002:timestamp"]
    for key, resolvers in yaml.SafeLoader.yaml_implicit_resolvers.items()
}


def _str_keys(obj: Any) -> Any:
    if isinstance(obj, dict):
        return {str(k): _str_keys(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_str_keys(v) for v in obj]
    return obj


def parse_yaml(text: str) -> Any:
    return _str_keys(yaml.load(text, Loader=_Loader))


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


@dataclass
class YamlDoc:
    """A YAML file: parsed data, the node tree (for line numbers) and any parse error."""

    path: Path
    rel: str
    data: Any = None
    node: Any = None
    error: str | None = None
    error_line: int | None = None

    @property
    def exists(self) -> bool:
        return self.path.exists()

    def line(self, keypath: list[Any] | tuple[Any, ...]) -> int | None:
        node = self.node
        if node is None:
            return None
        best = node.start_mark.line + 1
        for key in keypath:
            if isinstance(node, yaml.MappingNode):
                for k, v in node.value:
                    if str(k.value) == str(key):
                        node = v
                        break
                else:
                    return best
            elif isinstance(node, yaml.SequenceNode) and isinstance(key, int) and key < len(node.value):
                node = node.value[key]
            else:
                return best
            best = node.start_mark.line + 1
        return best


def load_yaml(path: Path, root: Path) -> YamlDoc:
    rel = path.relative_to(root).as_posix() if path.is_relative_to(root) else str(path)
    doc = YamlDoc(path=path, rel=rel)
    if not path.exists():
        return doc
    return load_yaml_text(path.read_text(encoding="utf-8"), doc)


def load_yaml_text(text: str, doc: YamlDoc) -> YamlDoc:
    try:
        doc.data = parse_yaml(text)
        doc.node = yaml.compose(text, Loader=_Loader)
    except yaml.YAMLError as exc:
        doc.error = str(exc).splitlines()[0] if str(exc) else "YAML error"
        mark = getattr(exc, "problem_mark", None)
        doc.error_line = mark.line + 1 if mark else None
    return doc


FRONT_MATTER = re.compile(r"\A---\n(.*?)\n---\n?", re.S)


@dataclass
class MdDoc:
    """A Markdown record with YAML front matter (decision, measurement, review)."""

    path: Path
    rel: str
    meta: Any = None
    body: str = ""
    error: str | None = None

    @staticmethod
    def load(path: Path, root: Path) -> "MdDoc":
        text = path.read_text(encoding="utf-8")
        doc = MdDoc(path=path, rel=path.relative_to(root).as_posix())
        m = FRONT_MATTER.match(text)
        if not m:
            doc.error = "no front matter"
            doc.body = text
            return doc
        try:
            doc.meta = parse_yaml(m.group(1))
        except yaml.YAMLError as exc:
            doc.error = str(exc).splitlines()[0]
        doc.body = text[m.end():]
        return doc


def find_root(start: Path) -> Path | None:
    start = start.resolve()
    for p in [start, *start.parents]:
        if (p / CONFIG_FILE).is_file():
            return p
    return None


@dataclass
class Dossier:
    root: Path
    _cache: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def open(cls, start: Path) -> "Dossier | None":
        root = find_root(start)
        return cls(root) if root else None

    # ---- configuration -------------------------------------------------
    @cached_property
    def config_doc(self) -> YamlDoc:
        return load_yaml(self.root / CONFIG_FILE, self.root)

    @property
    def config(self) -> dict:
        data = self.config_doc.data
        return data if isinstance(data, dict) else {}

    @property
    def lang(self) -> str:
        lang = self.config.get("language", "en")
        return lang if lang in ("en", "es") else "en"

    @property
    def board(self) -> str:
        return str(self.config.get("board") or self.root.name)

    def path(self, key: str) -> Path:
        overrides = self.config.get("paths") or {}
        return self.root / overrides.get(key, LAYOUT[key])

    def rel(self, path: Path) -> str:
        try:
            return path.relative_to(self.root).as_posix()
        except ValueError:
            return str(path)

    @property
    def cad_project(self) -> Path | None:
        cad = self.config.get("cad") or {}
        if cad.get("project"):
            return self.root / cad["project"]
        cad_dir = self.path("cad")
        if not cad_dir.is_dir():
            return None
        found = sorted(cad_dir.glob("*.kicad_pro")) or sorted(cad_dir.glob("*/*.kicad_pro"))
        return found[0] if len(found) == 1 else None

    def kicad_projects_elsewhere(self, limit: int = 5) -> list[str]:
        """KiCad projects anywhere in the dossier other than the one it uses (hidden folders skipped)."""
        found = []
        for dirpath, dirnames, filenames in os.walk(self.root):
            dirnames[:] = sorted(n for n in dirnames if not n.startswith(".") and not n.endswith("-backups")
                                 and n not in ("node_modules", "out"))
            for name in sorted(filenames):
                if name.endswith(".kicad_pro"):
                    p = Path(dirpath) / name
                    if p != self.cad_project:
                        found.append(self.rel(p))
                        if len(found) >= limit:
                            return found
        return found

    @property
    def cad_schematic(self) -> Path | None:
        pro = self.cad_project
        return pro.with_suffix(".kicad_sch") if pro else None

    @property
    def cad_board(self) -> Path | None:
        pro = self.cad_project
        return pro.with_suffix(".kicad_pcb") if pro else None

    # ---- YAML documents ------------------------------------------------
    def yaml(self, key: str) -> YamlDoc:
        if key not in self._cache:
            self._cache[key] = load_yaml(self.path(key), self.root)
        return self._cache[key]

    @property
    def requirements(self) -> list[dict]:
        data = self.yaml("requirements").data
        items = data.get("requirements") if isinstance(data, dict) else None
        return [r for r in items or [] if isinstance(r, dict)]

    @property
    def architecture(self) -> dict:
        data = self.yaml("architecture").data
        return data if isinstance(data, dict) else {}

    @property
    def options(self) -> list[dict]:
        data = self.yaml("options").data
        items = data.get("options") if isinstance(data, dict) else None
        return [o for o in items or [] if isinstance(o, dict)]

    @property
    def fab_profile(self) -> YamlDoc:
        return self.yaml("dfm_profile")

    @cached_property
    def parts(self) -> dict[str, YamlDoc]:
        folder = self.path("parts")
        if not folder.is_dir():
            return {}
        return {p.stem: load_yaml(p, self.root) for p in sorted(folder.glob("*.yaml"))}

    # ---- Markdown records ----------------------------------------------
    def _records(self, key: str, pattern: str) -> list[MdDoc]:
        folder = self.path(key)
        if not folder.is_dir():
            return []
        return [MdDoc.load(p, self.root) for p in sorted(folder.glob(pattern)) if re.match(r"^\d", p.name)]

    @cached_property
    def decisions(self) -> list[MdDoc]:
        return self._records("decisions", "*.md")

    @cached_property
    def measurements(self) -> list[MdDoc]:
        return self._records("measurements", "*.md")

    @cached_property
    def reviews(self) -> list[MdDoc]:
        return self._records("reviews", "*.md")

    def lock_path(self, phase: str) -> Path:
        return self.path("reviews") / f"{phase}.lock.yaml"

    def authors_path(self, phase: str) -> Path:
        return self.path("reviews") / f"{phase}.authors.yaml"

    def markdown_files(self) -> list[Path]:
        out = []
        for p in sorted(self.root.rglob("*.md")):
            parts = set(p.relative_to(self.root).parts[:-1])
            if parts & SKIP_DIRS or any(x.endswith("-backups") for x in parts):
                continue
            out.append(p)
        return out

    # ---- convenience ---------------------------------------------------
    @property
    def blocks(self) -> list[dict]:
        return [b for b in self.architecture.get("blocks") or [] if isinstance(b, dict)]

    @property
    def board_ports(self) -> list[dict]:
        return [p for p in self.architecture.get("board_ports") or [] if isinstance(p, dict)]

    @property
    def system(self) -> list[dict]:
        return [c for c in self.architecture.get("system") or [] if isinstance(c, dict)]

    @property
    def open_issues(self) -> list[dict]:
        return [i for i in self.architecture.get("open_issues") or [] if isinstance(i, dict)]

    @property
    def measurements_planned(self) -> list[dict]:
        return [m for m in self.architecture.get("measurements_planned") or [] if isinstance(m, dict)]
