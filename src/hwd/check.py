"""`hwd check`: everything that can be verified without a person."""

from __future__ import annotations

import datetime as dt
import re
from dataclasses import dataclass
from typing import Any, Iterable

import jsonschema

from . import dfm, kicad, lock, render, sheets, sign
from .i18n import label, msg
from .model import Dossier, MdDoc, YamlDoc, parse_yaml
from .refs import RefIndex
from .schemas import schema

LIFECYCLE_MAX_AGE_DAYS = 180


@dataclass
class Finding:
    severity: str  # error | warning | info
    code: str
    message: str
    file: str | None = None
    line: int | None = None

    def location(self) -> str:
        if not self.file:
            return ""
        return f"{self.file}:{self.line}" if self.line else self.file


class Checker:
    def __init__(self, d: Dossier, use_kicad: bool = True):
        self.d = d
        self.L = d.lang
        self.use_kicad = use_kicad
        self.findings: list[Finding] = []
        self.netlist: dict | None = None
        self.netlist_error: str | None = None

    # ---- reporting ---------------------------------------------------------
    def add(self, severity: str, code: str, key: str, file: str | None = None, line: int | None = None, **kw):
        self.findings.append(Finding(severity, code, msg(self.L, key, **kw), file, line))

    def add_raw(self, severity: str, code: str, text: str, file: str | None = None, line: int | None = None):
        self.findings.append(Finding(severity, code, text, file, line))

    # ---- entry point ------------------------------------------------------
    def run(self) -> list[Finding]:
        d = self.d
        cfg = d.config_doc
        if cfg.error:
            self.add("error", "yaml", "yaml_error", cfg.rel, cfg.error_line, err=cfg.error)
            return self.findings
        self.validate(cfg, "config")
        for key, kind, required in (
            ("requirements", "requirements", True),
            ("architecture", "architecture", True),
            ("options", "options", False),
        ):
            doc = d.yaml(key)
            if not doc.exists:
                if required:
                    self.add("error", "layout", "missing_file", what=key, path=doc.rel)
                continue
            self.validate(doc, kind)
        for doc in d.parts.values():
            self.validate(doc, "part")
        if d.fab_profile.exists:
            self.validate(d.fab_profile, "fab-profile")
        self.check_records()
        self.check_ids()
        self.check_refs()
        self.check_coverage()
        self.check_contract_values()
        self.check_issues()
        self.check_parts()
        self.check_generated()
        self.check_dfm()
        self.check_kicad()
        self.check_sheets()
        self.check_people()
        self.check_locks()
        self.check_author_files()
        return self.findings

    # ---- schema -------------------------------------------------------------
    def validate(self, doc: YamlDoc, kind: str) -> None:
        if doc.error:
            self.add("error", "yaml", "yaml_error", doc.rel, doc.error_line, err=doc.error)
            return
        self._validate_data(doc.data, kind, doc.rel, doc.line)

    def _validate_data(self, data: Any, kind: str, rel: str, line_of=None, base_line: int = 0) -> None:
        validator = jsonschema.Draft202012Validator(schema(kind))
        for err in sorted(validator.iter_errors(data), key=lambda e: list(e.absolute_path)):
            path = list(err.absolute_path)
            where = ".".join(str(p) for p in path) or "/"
            text = err.message
            if err.validator in ("oneOf", "anyOf") and err.context:
                text = err.context[0].message
            line = line_of(path) if line_of else None
            if line is None and base_line:
                line = base_line
            self.add("error", "schema", "schema", rel, line, where=where, msg=text)

    # ---- Markdown records ---------------------------------------------------
    def _check_record(self, m: MdDoc, kind: str) -> bool:
        if m.error:
            if m.error == "no front matter":
                self.add("error", "schema", "record_no_front_matter", m.rel, 1)
            else:
                self.add("error", "yaml", "yaml_error", m.rel, 1, err=m.error)
            return False
        self._validate_data(m.meta, kind, m.rel, base_line=1)
        return isinstance(m.meta, dict)

    def check_records(self) -> None:
        d = self.d
        ids = {m.meta.get("id") for m in d.decisions if isinstance(m.meta, dict)}
        for m in d.decisions:
            if not self._check_record(m, "decision"):
                continue
            num = re.match(r"^(\d+)", m.path.name)
            if num and isinstance(m.meta.get("id"), int) and int(num.group(1)) != m.meta["id"]:
                self.add("error", "decision", "decision_id_mismatch", m.rel, 1, num=num.group(1), id=m.meta["id"])
            if m.meta.get("status") == "superseded" and not m.meta.get("superseded_by"):
                self.add("warning", "decision", "decision_superseded", m.rel, 1, id=m.meta.get("id"))
            sb = m.meta.get("superseded_by")
            if sb and sb not in ids:
                self.add("error", "ref", "decision_superseded_by_missing", m.rel, 1, id=m.meta.get("id"), n=sb)
        planned = {p.get("id") for p in d.measurements_planned}
        for m in d.measurements:
            if self._check_record(m, "measurement") and m.meta.get("id") not in planned:
                self.add("warning", "measurement", "measurement_unplanned", m.rel, 1, id=m.meta.get("id"))
        for m in d.reviews:
            self._check_record(m, "review")

    # ---- ids ----------------------------------------------------------------
    def check_ids(self) -> None:
        d = self.d

        def dups(items: Iterable[tuple[Any, str, int | None]]):
            seen = set()
            for value, rel, line in items:
                if value in seen:
                    self.add("error", "id", "dup_id", rel, line, id=value)
                seen.add(value)

        req, arch, opt = d.yaml("requirements"), d.yaml("architecture"), d.yaml("options")
        dups((r.get("id"), req.rel, req.line(["requirements", i])) for i, r in enumerate(d.requirements))
        dups((b.get("id"), arch.rel, arch.line(["blocks", i])) for i, b in enumerate(d.blocks))
        dups((p.get("id"), arch.rel, arch.line(["board_ports", i])) for i, p in enumerate(d.board_ports))
        dups((c.get("param"), arch.rel, arch.line(["system", i])) for i, c in enumerate(d.system))
        dups((x.get("id"), arch.rel, arch.line(["open_issues", i])) for i, x in enumerate(d.open_issues))
        dups((x.get("id"), arch.rel, arch.line(["measurements_planned", i])) for i, x in enumerate(d.measurements_planned))
        dups((o.get("id"), opt.rel, opt.line(["options", i])) for i, o in enumerate(d.options))
        for bi, b in enumerate(d.blocks):
            dups((c.get("param"), arch.rel, arch.line(["blocks", bi, "contract", ci]))
                 for ci, c in enumerate(b.get("contract") or []) if isinstance(c, dict))
        dups((m.meta.get("id"), m.rel, 1) for m in d.decisions if isinstance(m.meta, dict))

    # ---- references -----------------------------------------------------------
    def _refs(self, value: Any) -> list[str]:
        if value is None:
            return []
        if isinstance(value, str):
            return [value]
        if isinstance(value, list):
            return [str(v) for v in value if isinstance(v, (str, int))]
        if isinstance(value, dict):
            return [str(v) for v in value.values() if isinstance(v, str)]
        return []

    def check_refs(self) -> None:
        d = self.d
        idx = RefIndex(d)

        def check(values: Any, doc_rel: str, line: int | None):
            for ref in self._refs(values):
                problem = idx.check(ref)
                if problem:
                    self.add("error", "ref", problem, doc_rel, line, ref=ref)

        req = d.yaml("requirements")
        for i, r in enumerate(d.requirements):
            for j, ref in enumerate(r.get("refs") or []):
                if idx.check(ref) == "bad_path":
                    self.add("error", "ref", "bad_path", req.rel, req.line(["requirements", i, "refs", j]), ref=ref)

        arch = d.yaml("architecture")
        a = arch.rel

        def contract(items, base):
            for ci, c in enumerate(items or []):
                if isinstance(c, dict):
                    check(c.get("source"), a, arch.line([*base, ci, "source"]))
                    check(c.get("verify"), a, arch.line([*base, ci, "verify"]))

        for pi, p in enumerate(d.board_ports):
            check(p.get("source"), a, arch.line(["board_ports", pi, "source"]))
            contract(p.get("contract"), ["board_ports", pi, "contract"])
            if p.get("contract_ref") and p["contract_ref"] not in idx.blocks:
                self.add("error", "ref", "bad_ref", a, arch.line(["board_ports", pi, "contract_ref"]), ref=p["contract_ref"])
        for bi, b in enumerate(d.blocks):
            check(b.get("requirements"), a, arch.line(["blocks", bi, "requirements"]))
            contract(b.get("contract"), ["blocks", bi, "contract"])
            for pi, p in enumerate(b.get("ports") or []):
                if isinstance(p, dict):
                    check(p.get("from"), a, arch.line(["blocks", bi, "ports", pi, "from"]))
                    check(p.get("to"), a, arch.line(["blocks", bi, "ports", pi, "to"]))
        contract(d.system, ["system"])
        for ci, c in enumerate(d.architecture.get("connections") or []):
            if isinstance(c, dict):
                check(c.get("from"), a, arch.line(["connections", ci]))
                check(c.get("to"), a, arch.line(["connections", ci]))
        for ii, i in enumerate(d.open_issues):
            check(i.get("blocks"), a, arch.line(["open_issues", ii, "blocks"]))
        for mi, m in enumerate(d.measurements_planned):
            check(m.get("closes"), a, arch.line(["measurements_planned", mi, "closes"]))

        opt = d.yaml("options")
        for oi, o in enumerate(d.options):
            check(o.get("requirement"), opt.rel, opt.line(["options", oi, "requirement"]))
            check(o.get("affects"), opt.rel, opt.line(["options", oi, "affects"]))

        for doc in d.parts.values():
            values = doc.data.get("values") if isinstance(doc.data, dict) else None
            for vi, v in enumerate(values or []):
                if isinstance(v, dict):
                    check(v.get("used_by"), doc.rel, doc.line(["values", vi, "used_by"]))

        for m in [*d.decisions, *d.measurements]:
            if isinstance(m.meta, dict):
                check(m.meta.get("affects"), m.rel, 1)
                check(m.meta.get("closes"), m.rel, 1)

    # ---- coverage ------------------------------------------------------------
    def check_coverage(self) -> None:
        d = self.d
        cited: set[str] = set()
        for b in d.blocks:
            cited |= set(b.get("requirements") or [])
        for c in [*d.system, *(c for b in d.blocks for c in b.get("contract") or []),
                  *(c for p in d.board_ports for c in p.get("contract") or [])]:
            if isinstance(c, dict):
                cited |= {r for r in self._refs(c.get("source")) if re.fullmatch(r"R\d+[a-z]?", r)}
        for p in d.board_ports:
            cited |= {r for r in self._refs(p.get("source")) if re.fullmatch(r"R\d+[a-z]?", r)}
        req = d.yaml("requirements")
        for i, r in enumerate(d.requirements):
            if r.get("id") not in cited:
                self.add("warning", "coverage", "req_uncovered", req.rel, req.line(["requirements", i]), id=r.get("id"))
        arch = d.yaml("architecture")
        for i, b in enumerate(d.blocks):
            if not b.get("contract"):
                self.add("warning", "coverage", "block_no_contract", arch.rel, arch.line(["blocks", i]), id=b.get("id"))

    def check_contract_values(self) -> None:
        d = self.d
        arch = d.yaml("architecture")
        groups = [(["system"], d.system)]
        groups += [(["blocks", i, "contract"], b.get("contract") or []) for i, b in enumerate(d.blocks)]
        groups += [(["board_ports", i, "contract"], p.get("contract") or []) for i, p in enumerate(d.board_ports)]
        for base, items in groups:
            for ci, c in enumerate(items):
                if not isinstance(c, dict):
                    continue
                line = arch.line([*base, ci])
                lo, typ, hi = c.get("min"), c.get("typ"), c.get("max")
                num = lambda x: isinstance(x, (int, float)) and not isinstance(x, bool)  # noqa: E731
                if num(lo) and num(hi) and lo > hi:
                    self.add("error", "contract", "min_gt_max", arch.rel, line, param=c.get("param"), min=lo, max=hi)
                if num(typ) and ((num(lo) and typ < lo) or (num(hi) and typ > hi)):
                    self.add("error", "contract", "typ_out", arch.rel, line, param=c.get("param"), typ=typ)
                if c.get("origin") == "proposed" and not c.get("derivation"):
                    self.add("info", "contract", "proposed_no_derivation", arch.rel, line, param=c.get("param"))

    def check_issues(self) -> None:
        d = self.d
        arch = d.yaml("architecture")
        decisions = {m.meta.get("id") for m in d.decisions if isinstance(m.meta, dict)}
        for i, issue in enumerate(d.open_issues):
            line = arch.line(["open_issues", i])
            dec = issue.get("decision")
            if dec is None:
                self.add("info", "issue", "open_issue", arch.rel, line, id=issue.get("id"), title=issue.get("title"))
            elif dec not in decisions:
                self.add("error", "ref", "issue_decision_missing", arch.rel, line, id=issue.get("id"), n=dec)

    # ---- parts -------------------------------------------------------------
    def check_parts(self) -> None:
        today = dt.date.today()
        for doc in self.d.parts.values():
            data = doc.data if isinstance(doc.data, dict) else {}
            mpn = (data.get("part") or {}).get("mpn", doc.path.stem)
            lc = data.get("lifecycle") or {}
            status, checked = lc.get("status"), lc.get("checked")
            if status and status != "active":
                sev = "warning" if status in ("nrnd", "unknown") else "error"
                self.add(sev, "lifecycle", "lifecycle", doc.rel, doc.line(["lifecycle", "status"]),
                         mpn=mpn, status=status, date=checked)
            if isinstance(checked, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", checked):
                if (today - dt.date.fromisoformat(checked)).days > LIFECYCLE_MAX_AGE_DAYS:
                    self.add("warning", "lifecycle", "lifecycle_stale", doc.rel, doc.line(["lifecycle", "checked"]),
                             mpn=mpn, date=checked, days=LIFECYCLE_MAX_AGE_DAYS)
            unverified = [v.get("id") for v in data.get("values") or [] if isinstance(v, dict) and not v.get("verified")]
            if unverified:
                self.add("info", "datasheet", "unverified_values", doc.rel, doc.line(["values"]),
                         mpn=mpn, n=len(unverified), ids=", ".join(map(str, unverified)))

    # ---- generated content ---------------------------------------------------
    def check_generated(self) -> None:
        d = self.d
        for path, (new, errors, old) in render.stale_files(d).items():
            rel = d.rel(path)
            for spec, line, err in errors:
                if err == "unclosed":
                    self.add("error", "render", "render_unclosed", rel, line, name=spec)
                else:
                    text = msg(self.L, "render_unknown") if err == "unknown generator" else err
                    self.add("error", "render", "render_error", rel, line, name=spec, err=text)
            if new != old:
                for spec, start, end, line in render.blocks_in(old):
                    if end < 0:
                        continue
                    try:
                        body = render.render_block(d, path, spec)
                    except render.RenderError:
                        continue
                    if old[start:end] != body:
                        self.add("error", "render", "render_stale", rel, line, name=spec)

    def check_dfm(self) -> None:
        d = self.d
        doc = d.fab_profile
        target, expected, current = render.dfm_state(d)
        if expected is None:
            if not doc.exists:
                self.add("info", "dfm", "dfm_none", path=doc.rel)
            return
        rules, caps = doc.data.get("rules") or {}, doc.data.get("capabilities") or {}
        for key, value in rules.items():
            if isinstance(value, (int, float)) and isinstance(caps.get(key), (int, float)) and value < caps[key]:
                self.add("error", "dfm", "dfm_rule_below", doc.rel, doc.line(["rules", key]), key=key, rule=value, cap=caps[key])
        rel = d.rel(target)
        if current is not None and not dfm.is_generated(current):
            self.add("error", "dfm", "dfm_handwritten", rel, path=rel)
            return
        if current != expected:
            self.add("error", "dfm", "dfm_stale", rel, path=rel)
            return
        if self.use_kicad and kicad.cli():
            try:
                ok = kicad.verify_rules(current)
            except (kicad.KicadError, OSError) as exc:
                self.add("warning", "dfm", "dfm_unverified", rel, err=str(exc))
                return
            if not ok:
                self.add("error", "dfm", "dfm_invalid", rel, path=rel)

    # ---- KiCad -------------------------------------------------------------
    def load_netlist(self) -> dict | None:
        if self.netlist is not None or self.netlist_error is not None:
            return self.netlist
        sch = self.d.cad_schematic
        if not sch or not sch.exists():
            self.netlist_error = "no_project"
            return None
        if not kicad.cli():
            self.netlist_error = "no_cli"
            return None
        try:
            self.netlist = kicad.read_schematic(sch)
        except (kicad.KicadError, OSError, Exception) as exc:  # noqa: BLE001 - any failure is reported
            self.netlist_error = str(exc)
        return self.netlist

    def check_kicad(self) -> None:
        if not self.use_kicad:
            return
        d = self.d
        net = self.load_netlist()
        if net is None:
            if self.netlist_error == "no_project":
                expected = d.rel(d.cad_project) if d.cad_project else None
                elsewhere = d.kicad_projects_elsewhere()
                if elsewhere:
                    self.add("warning", "kicad", "kicad_project_elsewhere", expected=expected or "cad/",
                             found=", ".join(elsewhere))
                elif expected:
                    self.add("info", "kicad", "kicad_no_project_at", path=expected)
                else:
                    self.add("info", "kicad", "kicad_no_project")
            elif self.netlist_error == "no_cli":
                self.add("warning", "kicad", "kicad_missing")
            else:
                self.add("error", "kicad", "kicad_netlist_fail", d.rel(d.cad_schematic), err=self.netlist_error)
            return
        comps = net["components"]
        sch_rel = d.rel(d.cad_schematic)
        opt = d.yaml("options")
        for oi, o in enumerate(d.options):
            parts = [p for p in o.get("parts") or [] if isinstance(p, dict)]
            if o.get("state") in ("in_schematic", "built") and not parts:
                self.add("error", "option", "opt_no_parts", opt.rel, opt.line(["options", oi]), opt=o.get("id"), state=o.get("state"))
            for pi, p in enumerate(parts):
                ref = p.get("ref")
                line = opt.line(["options", oi, "parts", pi])
                if ref not in comps:
                    if o.get("state") != "planned":
                        self.add("error", "option", "opt_ref_missing", opt.rel, line, opt=o.get("id"), ref=ref)
                    continue
                actual = "dnp" if comps[ref]["dnp"] else "fitted"
                if p.get("default") != actual:
                    self.add("error", "option", "opt_dnp_mismatch", opt.rel, line, opt=o.get("id"), ref=ref,
                             expected=p.get("default"), actual=actual)
        by_mpn: dict[str, list[str]] = {}
        for ref, c in comps.items():
            if c["mpn"]:
                by_mpn.setdefault(c["mpn"], []).append(ref)
        for doc in d.parts.values():
            part = (doc.data or {}).get("part") or {} if isinstance(doc.data, dict) else {}
            mpn = part.get("mpn")
            refs = by_mpn.get(mpn, [])
            if part.get("placement") == "on_board" and not refs:
                self.add("warning", "bom", "part_not_in_bom", doc.rel, doc.line(["part", "mpn"]), file=doc.rel, mpn=mpn)
            for ref in refs:
                got = comps[ref]["manufacturer"]
                if got and part.get("manufacturer") and got.strip().lower() != part["manufacturer"].strip().lower():
                    self.add("warning", "bom", "part_mfr_mismatch", sch_rel, ref=ref, got=got, file=doc.rel, exp=part["manufacturer"])
        if (d.config.get("kicad") or {}).get("require_mpn", True):
            missing = sorted(r for r, c in comps.items() if not c["mpn"] and not c["dnp"] and not c["exclude_from_bom"])
            if missing:
                self.add("warning", "bom", "no_mpn", sch_rel, n=len(missing), refs=", ".join(missing[:20]))
        arch = d.yaml("architecture")
        if comps:
            for pi, p in enumerate(d.board_ports):
                if p.get("refdes") and p["refdes"] not in comps:
                    self.add("error", "kicad", "port_refdes_missing", arch.rel, arch.line(["board_ports", pi, "refdes"]),
                             id=p.get("id"), ref=p["refdes"])
            sheets = {s.strip("/").split("/")[-1] for s in net["sheets"]} | set(net["sheets"])
            for bi, b in enumerate(d.blocks):
                for sheet in self._refs(b.get("sheet")):
                    if sheet not in sheets and sheet.strip("/") not in sheets:
                        self.add("error", "kicad", "sheet_missing", arch.rel, arch.line(["blocks", bi, "sheet"]),
                                 id=b.get("id"), sheet=sheet)
        else:
            self.add("info", "kicad", "kicad_empty", sch_rel)

    # ---- locks -------------------------------------------------------------
    def check_locks(self) -> None:
        d = self.d
        for phase in lock.PHASES:
            lk = lock.read_lock(d, phase)
            if not lk:
                continue
            rel = d.rel(d.lock_path(phase))
            self._validate_data(lk, "lock", rel, base_line=1)
            snap = lk.get("snapshot") or {}
            if lk.get("sha256") != lock.digest(snap):
                self.add("error", "lock", "lock_corrupt", rel, path=rel)
            self.check_lock_signatures(phase, lk, rel)
            self.check_upstream(phase, lk, rel)
            if phase == "schematic":
                net = self.load_netlist() if self.use_kicad else None
                if net is None:
                    self.add("warning", "lock", "lock_unavailable", rel, phase=phase,
                             why=self.netlist_error or "kicad disabled")
                    continue
                current = kicad.schematic_snapshot(net, lock.snapshot_format(lk))
            elif phase == "architecture":
                current = lock.snapshot(d, phase)
            else:
                continue
            changes = lock.diff(snap, current)
            if changes:
                head = msg(self.L, "lock_drift", phase=phase, date=lk.get("approved_on"), by=lk.get("approved_by"))
                self.add_raw("error", "lock", head + "\n" + "\n".join(changes), rel)

    def check_upstream(self, phase: str, lk: dict, rel: str) -> None:
        """An approval stands on the approval of the phase above: if that one changed, review again."""
        status = lock.upstream_status(self.d, phase, lk)
        if not status:
            return
        kind, info = status
        severity = "error" if kind == "stale" else "warning"
        self.add(severity, "upstream", f"upstream_{kind}", rel, phase=label(self.L, f"phase.{phase}"),
                 phase_id=phase, up=label(self.L, f"phase.{info['up']}"), date=lk.get("approved_on"),
                 up_on=info.get("up_on"), up_by=info.get("up_by"))


    # ---- architecture sheets -----------------------------------------------------------------
    def check_sheets(self) -> None:
        """When the root schematic draws the architecture (`hwd sheets`), compare it with the architecture."""
        try:
            p = sheets.plan(self.d)
        except (sheets.SheetsError, OSError, ValueError):
            return
        drawn = {s for s in p.existing if s in p.wanted}
        if not drawn:
            return  # the root does not draw the architecture: nothing to compare
        rel = self.d.rel(p.root)
        for name in p.extra_sheets:
            self.add("warning", "sheets", "sheet_not_in_architecture", rel, sheet=name)
        for sheet, pin in p.extra_pins:
            self.add("warning", "sheets", "sheet_pin_not_a_port", rel, sheet=sheet, pin=pin)
        missing = p.added_sheets + [f"{s}.{pin}" for s, pin in p.added_pins]
        if missing:
            self.add("info", "sheets", "sheets_missing", rel, what=", ".join(missing))

    # ---- signatures ---------------------------------------------------------------------
    def check_people(self) -> None:
        """people.yaml: valid, signed by one of its owners, and that owner's key trusted on this machine."""
        d = self.d
        self.people: dict | None = None
        doc = d.yaml("people")
        if not doc.exists:
            return
        if doc.error or not isinstance(doc.data, dict):
            self.validate(doc, "people")
            return
        self.validate(doc, "people")
        data = doc.data
        self.people = data
        if not sign.ssh_keygen():
            self.add("warning", "signature", "signatures_unverified", doc.rel)
            self.people = None
            return
        ids = [p.get("id") for p in sign.persons(data)]
        for o in sign.owners(data):
            if o not in ids:
                self.add("error", "signature", "people_owner_missing", doc.rel, id=o)
        e = data.get("signature")
        if not isinstance(e, dict):
            self.add("error", "signature", "people_unsigned", doc.rel)
            return
        why = sign.check_entry(data, e)
        st = e.get("signed") or {}
        if why:
            self.add("error", "signature", "signature_invalid", doc.rel, role=e.get("role"), by=e.get("by"),
                     why=label(self.L, f"sigwhy.{why}"))
        elif e.get("role") != "owner" or e.get("by") not in sign.owners(data):
            self.add("error", "signature", "people_not_owner", doc.rel, by=e.get("by"))
        elif {k: st.get(k) for k in ("kind", "project", "sha256")} != sign.people_statement(d.config.get("project"), data):
            self.add("error", "signature", "people_changed", doc.rel, by=e.get("by"), date=e.get("date"))
        else:
            fp = e.get("key")
            pinned = sign.pinned_keys()
            if fp in pinned or fp == sign.own_fingerprint():
                return
            if pinned:
                self.add("error", "signature", "people_owner_untrusted", doc.rel, by=e.get("by"), fp=fp)
            else:
                self.add("warning", "signature", "people_owner_not_pinned", doc.rel, by=e.get("by"), fp=fp)

    def _signature_ok(self, e: Any, rel: str, kind: str, phase: str, digest: str | None) -> bool:
        why = sign.check_entry(self.people, e)
        if why:
            role, by = (e.get("role"), e.get("by")) if isinstance(e, dict) else ("?", "?")
            self.add("error", "signature", "signature_invalid", rel, role=role, by=by, why=label(self.L, f"sigwhy.{why}"))
            return False
        st = e["signed"]
        if (st.get("kind") != kind or st.get("phase") != phase or st.get("project") != self.d.config.get("project")
                or (digest is not None and st.get("sha256") != digest)):
            self.add("error", "signature", "signature_other", rel, role=e.get("role"), by=e.get("by"), phase=phase)
            return False
        return True

    def check_lock_signatures(self, phase: str, lk: dict, rel: str) -> None:
        """With people.yaml, a lock stands only with valid signatures: its authors' and its reviewer's."""
        sigs = [e for e in lk.get("signatures") or []]
        if self.people is None:
            if sigs and not self.d.yaml("people").exists:
                self.add("error", "signature", "signatures_without_people", rel, people=self.d.yaml("people").rel)
            return
        if not sigs:
            self.add("error", "signature", "lock_unsigned", rel, phase=phase)
            return
        digest = lk.get("sha256")
        authors = [e for e in sigs if isinstance(e, dict) and e.get("role") == "author"]
        reviewers = [e for e in sigs if isinstance(e, dict) and e.get("role") == "reviewer"]
        good_authors = [e for e in authors if self._signature_ok(e, rel, sign.AUTHOR_KIND, phase, digest)]
        if not authors:
            self.add("error", "signature", "lock_no_author", rel, phase=phase)
        if len(reviewers) != 1:
            self.add("error", "signature", "lock_no_reviewer", rel, phase=phase)
            return
        r = reviewers[0]
        if not self._signature_ok(r, rel, sign.REVIEW_KIND, phase, digest):
            return
        st = r["signed"]
        if r.get("by") != lk.get("approved_by") or st.get("record") != lk.get("record"):
            self.add("error", "signature", "signature_other", rel, role="reviewer", by=r.get("by"), phase=phase)
            return
        if sorted(st.get("authors") or []) != sorted({e.get("by") for e in good_authors}):
            self.add("error", "signature", "lock_authors_differ", rel, by=r.get("by"))
        record = self.d.root / st["record"] if st.get("record") else None
        if record and sign.file_sha256(record) != st.get("record_sha256"):
            self.add("error", "signature", "record_changed", rel, record=st.get("record"), by=r.get("by"),
                     date=r.get("date"))
        if r.get("by") in (st.get("authors") or []) and not sign.self_review_allowed(self.people):
            self.add("warning", "signature", "self_reviewed", rel, by=r.get("by"), phase=phase)

    def check_author_files(self) -> None:
        """reviews/<phase>.authors.yaml: every author signature in it verifies."""
        d = self.d
        for phase in lock.LOCKABLE:
            path = d.authors_path(phase)
            if not path.exists():
                continue
            rel = d.rel(path)
            try:
                data = parse_yaml(path.read_text(encoding="utf-8"))
            except Exception as exc:  # noqa: BLE001 - report any parse error as a finding
                self.add("error", "yaml", "yaml_error", rel, err=str(exc))
                continue
            self._validate_data(data, "authors", rel, base_line=1)
            if self.people is None:
                if not d.yaml("people").exists:
                    self.add("error", "signature", "signatures_without_people", rel, people=d.yaml("people").rel)
                continue
            for e in (data or {}).get("signatures") or []:
                self._signature_ok(e, rel, sign.AUTHOR_KIND, phase, None)


def run_checks(d: Dossier, use_kicad: bool = True) -> list[Finding]:
    return Checker(d, use_kicad=use_kicad).run()
