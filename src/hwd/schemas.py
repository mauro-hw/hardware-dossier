"""JSON Schemas of every dossier file (the normative part of SPEC.md). `hwd schema KIND` prints them."""

from __future__ import annotations

from typing import Any

SCHEMA_DIALECT = "https://json-schema.org/draft/2020-12/schema"

TEXT = {"type": "string"}
TEXTS = {"type": "array", "items": TEXT}
NUM_OR_STR = {"type": ["number", "string"]}
DATE = {"type": "string", "pattern": r"^\d{4}-\d{2}(-\d{2})?$"}
REF = {"type": "string", "minLength": 1}
REF_LIST = {"type": "array", "items": REF}
REFS = {"oneOf": [REF, REF_LIST]}
REQ_ID = {"type": "string", "pattern": r"^R\d+[a-z]?$"}
IDENT = {"type": "string", "pattern": r"^[a-z][a-z0-9_]*$"}
ORIGIN = {"enum": ["requirement", "datasheet", "proposed", "decision", "measurement"]}
HEADER = {"dossier": {"type": "string"}, "kind": TEXT}


def _obj(props: dict, required: list[str] | None = None, extra: bool = False) -> dict:
    out: dict[str, Any] = {"type": "object", "properties": props, "additionalProperties": extra}
    if required:
        out["required"] = required
    return out


CONTRACT_ITEM = _obj(
    {
        "param": IDENT,
        "min": NUM_OR_STR,
        "typ": NUM_OR_STR,
        "max": NUM_OR_STR,
        "value": NUM_OR_STR,
        "unit": TEXT,
        "tolerance": NUM_OR_STR,
        "settings": {"type": "array"},
        "conditions": TEXT,
        "origin": ORIGIN,
        "source": REFS,
        "derivation": TEXT,
        "verify": REF_LIST,
        "note": TEXT,
        "items": TEXTS,
    },
    ["param", "origin"],
)
CONTRACT_ITEM["anyOf"] = [{"required": [k]} for k in ("min", "typ", "max", "value", "items")]

FROM_TO = {"oneOf": [REF, REF_LIST, {"type": "object", "additionalProperties": REF}]}

PORT = _obj(
    {
        "id": IDENT,
        "direction": {"enum": ["in", "out", "inout", "power"]},
        "net": TEXT,
        "from": {"oneOf": [FROM_TO, {"type": "null"}]},
        "to": FROM_TO,
        "note": TEXT,
    },
    ["id", "direction"],
)

BLOCK = _obj(
    {
        "id": IDENT,
        "name": TEXT,
        "purpose": TEXT,
        "instances": TEXTS,
        "requirements": {"type": "array", "items": REQ_ID},
        "placement": TEXT,
        "sheet": {"oneOf": [TEXT, TEXTS]},
        "ports": {"type": "array", "items": PORT},
        "contract": {"type": "array", "items": CONTRACT_ITEM},
        "notes": TEXTS,
    },
    ["id", "name", "contract"],
)

BOARD_PORT = _obj(
    {
        "id": IDENT,
        "name": TEXT,
        "refdes": TEXT,
        "pins": {"type": "object", "additionalProperties": TEXT},
        "source": REFS,
        "contract": {"type": "array", "items": CONTRACT_ITEM},
        "contract_ref": IDENT,
        "note": TEXT,
    },
    ["id", "name"],
)

CONNECTION = _obj({"from": REF, "to": REFS, "net": TEXT, "note": TEXT}, ["from", "to"])

ISSUE = _obj(
    {
        "id": {"type": "string", "pattern": r"^ISSUE-\d+$"},
        "title": TEXT,
        "detail": TEXT,
        "options": TEXTS,
        "blocks": REF_LIST,
        "decision": {"type": ["integer", "null"]},
    },
    ["id", "title", "decision"],
)

PLANNED_MEASUREMENT = _obj(
    {"id": {"type": "string", "pattern": r"^M\d+$"}, "what": TEXT, "closes": REF_LIST},
    ["id", "what"],
)

ARCHITECTURE = _obj(
    {
        **HEADER,
        "kind": {"const": "architecture"},
        "board": TEXT,
        "board_ports": {"type": "array", "items": BOARD_PORT},
        "blocks": {"type": "array", "items": BLOCK},
        "system": {"type": "array", "items": CONTRACT_ITEM},
        "connections": {"type": "array", "items": CONNECTION},
        "open_issues": {"type": "array", "items": ISSUE},
        "measurements_planned": {"type": "array", "items": PLANNED_MEASUREMENT},
    },
    ["dossier", "kind", "blocks"],
)

REQUIREMENTS = _obj(
    {
        **HEADER,
        "kind": {"const": "requirements"},
        "requirements": {
            "type": "array",
            "items": _obj({"id": REQ_ID, "title": TEXT, "value": TEXT, "why": TEXT, "refs": TEXTS}, ["id", "title", "value"]),
        },
    },
    ["dossier", "kind", "requirements"],
)

OPTION = _obj(
    {
        "id": {"type": "string", "pattern": r"^OPT-\d+$"},
        "title": TEXT,
        "requirement": REFS,
        "state": {"enum": ["planned", "in_schematic", "built", "retired"]},
        "parts": {
            "type": "array",
            "items": _obj({"ref": TEXT, "default": {"enum": ["fitted", "dnp"]}, "note": TEXT}, ["ref", "default"]),
        },
        "parts_planned": TEXT,
        "default": TEXT,
        "alternatives": TEXTS,
        "why": TEXT,
        "costs": TEXTS,
        "constraints": TEXTS,
        "mechanism_candidates": TEXTS,
        "how_to_switch": TEXT,
        "affects": REF_LIST,
        "used": {
            "type": "array",
            "items": _obj({"release": TEXT, "date": DATE, "setting": TEXT, "note": TEXT}, ["release", "setting"]),
        },
    },
    ["id", "title", "requirement", "state", "default", "why"],
)

OPTIONS = _obj(
    {**HEADER, "kind": {"const": "options"}, "board": TEXT, "options": {"type": "array", "items": OPTION}},
    ["dossier", "kind", "options"],
)

PAGE = {"oneOf": [{"type": "integer"}, {"type": "array", "items": {"type": "integer"}}]}
PART_VALUE = _obj(
    {
        "id": IDENT,
        "parameter": TEXT,
        "min": NUM_OR_STR,
        "typ": NUM_OR_STR,
        "max": NUM_OR_STR,
        "unit": TEXT,
        "conditions": TEXT,
        "page": PAGE,
        "verified": {"type": "boolean"},
        "note": TEXT,
        "used_by": REF_LIST,
    },
    ["id", "parameter", "page", "verified"],
)

PART = _obj(
    {
        **HEADER,
        "kind": {"const": "part"},
        "part": _obj(
            {
                "manufacturer": TEXT,
                "mpn": TEXT,
                "description": TEXT,
                "placement": {"enum": ["on_board", "off_board"]},
                "used_in": TEXTS,
                "purchasing": TEXT,
                "distributors": {"type": "object", "additionalProperties": TEXT},
            },
            ["manufacturer", "mpn", "placement"],
        ),
        "datasheet": _obj(
            {
                "title": TEXT,
                "revision": TEXT,
                "revision_date": DATE,
                "pages": {"type": "integer"},
                "url": TEXT,
                "landing_page": TEXT,
                "retrieved": DATE,
                "sha256": {"type": "string", "pattern": r"^[0-9a-f]{64}$"},
                "http_last_modified": DATE,
                "mirrors": {"type": "array", "items": _obj({"url": TEXT, "note": TEXT}, ["url"])},
                "committed": {"type": "boolean"},
            },
            ["url", "revision", "retrieved", "sha256"],
        ),
        "lifecycle": _obj(
            {
                "status": {"enum": ["active", "nrnd", "eol", "obsolete", "unknown"]},
                "source": TEXT,
                "evidence": TEXT,
                "checked": DATE,
                "distributors": {"type": "object"},
                "impact": TEXT,
            },
            ["status", "checked"],
        ),
        "notices": {"type": "object"},
        "values": {"type": "array", "items": PART_VALUE},
        "pinout": _obj(
            {
                "page": PAGE,
                "verified": {"type": "boolean"},
                "pins": {"type": "object", "additionalProperties": _obj({"name": TEXT, "note": TEXT}, ["name"])},
            },
            ["pins"],
        ),
        "doc_checks": {"type": "array"},
        "alternates": {"type": "array"},
    },
    ["dossier", "kind", "part", "datasheet", "lifecycle"],
)

FAB_KEYS = [
    "track_width_min",
    "clearance_min",
    "hole_min",
    "via_hole_min",
    "via_diameter_min",
    "annular_ring_min",
    "hole_to_hole_min",
    "copper_to_hole_min",
    "copper_to_edge_min",
    "silk_text_height_min",
    "silk_text_thickness_min",
]
FAB_VALUES = _obj({k: {"type": "number", "exclusiveMinimum": 0} for k in FAB_KEYS})
FAB_PROFILE = _obj(
    {
        **HEADER,
        "kind": {"const": "fab-profile"},
        "fab": _obj({"name": TEXT, "process": TEXT, "url": TEXT, "retrieved": DATE, "notes": TEXT}, ["name", "process"]),
        "units": {"const": "mm"},
        "capabilities": FAB_VALUES,
        "rules": FAB_VALUES,
        "notes": {"type": "object", "additionalProperties": TEXT},
    },
    ["dossier", "kind", "fab", "units", "capabilities"],
)

CONFIG = _obj(
    {
        "dossier": {"type": "string"},
        "project": TEXT,
        "title": TEXT,
        "language": {"enum": ["en", "es"]},
        "board": TEXT,
        "cad": _obj({"tool": {"const": "kicad"}, "project": TEXT}, ["tool"]),
        "kicad": _obj({"require_mpn": {"type": "boolean"}}),
        "paths": {"type": "object", "additionalProperties": TEXT},
    },
    ["dossier", "project", "board"],
)

DECISION = _obj(
    {
        "id": {"type": "integer", "minimum": 1},
        "title": TEXT,
        "status": {"enum": ["proposed", "accepted", "rejected", "superseded"]},
        "date": DATE,
        "supersedes": {"type": "array", "items": {"type": "integer"}},
        "superseded_by": {"type": ["integer", "null"]},
        "affects": REF_LIST,
    },
    ["id", "title", "status", "date"],
)

MEASUREMENT = _obj(
    {
        "id": {"type": "string", "pattern": r"^M\d+$"},
        "title": TEXT,
        "date": DATE,
        "closes": REF_LIST,
        "result": {"enum": ["pass", "fail", "partial", "info"]},
        "instruments": TEXTS,
    },
    ["id", "title", "date", "result"],
)

REVIEW = _obj(
    {
        "phase": {"enum": ["architecture", "schematic", "layout"]},
        "date": DATE,
        "reviewers": TEXTS,
        "result": {"enum": ["approved", "changes_requested"]},
    },
    ["phase", "date", "reviewers", "result"],
)

PERSON_ID = {"type": "string", "pattern": r"^[a-z0-9][a-z0-9._/-]*$"}
SIGNATURE = _obj(
    {
        "role": {"enum": ["author", "reviewer", "owner"]},
        "by": PERSON_ID,
        "date": DATE,
        "key": {"type": "string", "pattern": r"^SHA256:[A-Za-z0-9+/]+$"},
        "signed": {"type": "object"},
        "sig": TEXT,
    },
    ["role", "by", "date", "key", "signed", "sig"],
)
PEOPLE = _obj(
    {
        **HEADER,
        "owners": {"type": "array", "items": PERSON_ID, "minItems": 1},
        "policy": _obj({"self_review": {"type": "boolean"}}),
        "people": {
            "type": "array",
            "minItems": 1,
            "items": _obj(
                {
                    "id": PERSON_ID,
                    "name": TEXT,
                    "contact": TEXT,
                    "keys": {
                        "type": "array",
                        "minItems": 1,
                        "items": _obj({"key": TEXT, "since": DATE, "until": DATE, "note": TEXT}, ["key"]),
                    },
                },
                ["id", "name", "keys"],
            ),
        },
        "signature": SIGNATURE,
    },
    ["owners", "people"],
)
AUTHORS = _obj(
    {"phase": {"enum": ["architecture", "schematic", "layout"]}, "signatures": {"type": "array", "items": SIGNATURE}},
    ["phase", "signatures"],
)

LOCK = _obj(
    {
        "phase": {"enum": ["architecture", "schematic", "layout"]},
        "approved_by": TEXT,
        "approved_on": DATE,
        "record": {"type": ["string", "null"]},
        "sha256": {"type": "string", "pattern": r"^[0-9a-f]{64}$"},
        "tool": TEXT,
        "format": {"type": "integer", "minimum": 1},
        "upstream": {
            "type": ["object", "null"],
            "properties": {
                "phase": {"enum": ["architecture", "schematic"]},
                "sha256": {"type": ["string", "null"], "pattern": r"^[0-9a-f]{64}$"},
                "approved_by": {"type": ["string", "null"]},
                "approved_on": {"type": ["string", "null"]},
            },
            "required": ["phase", "sha256"],
            "additionalProperties": False,
        },
        "snapshot": {"type": "object"},
        "history": {"type": "array"},
        "signatures": {"type": "array", "items": SIGNATURE},
    },
    ["phase", "approved_by", "approved_on", "sha256", "snapshot"],
)

SCHEMAS: dict[str, dict] = {
    "config": CONFIG,
    "requirements": REQUIREMENTS,
    "architecture": ARCHITECTURE,
    "options": OPTIONS,
    "part": PART,
    "fab-profile": FAB_PROFILE,
    "decision": DECISION,
    "measurement": MEASUREMENT,
    "review": REVIEW,
    "lock": LOCK,
    "people": PEOPLE,
    "authors": AUTHORS,
}


def schema(kind: str) -> dict:
    return {"$schema": SCHEMA_DIALECT, "title": f"Hardware Dossier {kind}", **SCHEMAS[kind]}
