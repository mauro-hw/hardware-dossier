"""DFM: the fab's capabilities as data -> KiCad custom design rules (.kicad_dru), never edited by hand."""

from __future__ import annotations

from pathlib import Path

from . import __version__
from .model import Dossier, sha256_bytes

GENERATED_MARK = "# hwd:generated"

# capability key -> (KiCad constraint, condition, layer, label en, label es)
CAPABILITIES: list[tuple[str, str, str | None, str | None, str, str]] = [
    ("track_width_min", "track_width", None, None, "Track width", "Ancho de pista"),
    ("clearance_min", "clearance", None, None, "Copper clearance", "Separación entre cobres"),
    ("hole_min", "hole_size", None, None, "Drill (any hole)", "Taladro (cualquier agujero)"),
    ("via_hole_min", "hole_size", "A.Type == 'Via'", None, "Via drill", "Taladro de vía"),
    ("via_diameter_min", "via_diameter", None, None, "Via diameter", "Diámetro de vía"),
    ("annular_ring_min", "annular_width", None, None, "Annular ring", "Anillo anular"),
    ("hole_to_hole_min", "hole_to_hole", None, None, "Hole to hole", "Agujero a agujero"),
    ("copper_to_hole_min", "hole_clearance", None, None, "Copper to hole", "Cobre a agujero"),
    ("copper_to_edge_min", "edge_clearance", None, None, "Copper to board edge", "Cobre al borde"),
    ("silk_text_height_min", "text_height", None, "?.Silkscreen", "Silkscreen text height", "Altura de texto de serigrafía"),
    ("silk_text_thickness_min", "text_thickness", None, "?.Silkscreen", "Silkscreen text stroke", "Trazo de texto de serigrafía"),
]


def target_path(d: Dossier) -> Path:
    """KiCad only reads <project>.kicad_dru next to the project, so the rules are generated there."""
    pro = d.cad_project
    if pro:
        return pro.with_suffix(".kicad_dru")
    return d.path("dfm_generated") / f"{d.board}.kicad_dru"


def effective_rules(profile: dict) -> dict[str, float]:
    caps = profile.get("capabilities") or {}
    rules = profile.get("rules") or {}
    out = {}
    for key, *_ in CAPABILITIES:
        values = [v for v in (caps.get(key), rules.get(key)) if isinstance(v, (int, float))]
        if values:
            out[key] = max(values)
    return out


def _mm(v: float) -> str:
    return f"{v:g}mm"


def generate(profile: dict, profile_bytes: bytes, source_rel: str) -> str:
    fab = profile.get("fab") or {}
    values = effective_rules(profile)
    lines = [
        "(version 1)",
        f"{GENERATED_MARK} by hwd {__version__} from {source_rel} (sha256 {sha256_bytes(profile_bytes)[:16]}).",
        "# Do not edit: change the fab profile and run `hwd render`.",
        f"# Fab: {fab.get('name', '?')} / {fab.get('process', '?')}",
    ]
    for key, constraint, condition, layer, *_ in CAPABILITIES:
        if key not in values:
            continue
        lines.append(f'(rule "hwd {key}"')
        if layer:
            lines.append(f'\t(layer "{layer}")')
        if condition:
            lines.append(f'\t(condition "{condition}")')
        lines.append(f"\t(constraint {constraint} (min {_mm(values[key])})))")
    return "\n".join(lines) + "\n"


def is_generated(text: str) -> bool:
    return GENERATED_MARK in text


def table_rows(profile: dict, lang: str) -> list[list[str]]:
    caps = profile.get("capabilities") or {}
    rules = profile.get("rules") or {}
    rows = []
    for key, constraint, condition, layer, en, es in CAPABILITIES:
        if key not in caps and key not in rules:
            continue
        where = " ".join(x for x in (constraint, f"[{layer}]" if layer else "", f"({condition})" if condition else "") if x)
        rows.append([
            es if lang == "es" else en,
            f"{caps[key]:g} mm" if key in caps else "",
            f"{rules[key]:g} mm" if key in rules else "",
            f"`{where}`",
        ])
    return rows
