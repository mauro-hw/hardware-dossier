"""Messages and generated-text labels. The dossier's `language` picks the column (en, es)."""

from __future__ import annotations

MESSAGES: dict[str, tuple[str, str]] = {
    # ---- check: structure ------------------------------------------------
    "no_dossier": ("No dossier.yaml found here or in any parent folder (run `hwd init`).",
                   "No hay dossier.yaml aquí ni en ninguna carpeta superior (ejecuta `hwd init`)."),
    "yaml_error": ("YAML error: {err}", "Error de YAML: {err}"),
    "schema": ("{where}: {msg}", "{where}: {msg}"),
    "missing_file": ("Missing {what} ({path}).", "Falta {what} ({path})."),
    "dup_id": ("Duplicate id {id}.", "Id duplicado: {id}."),
    "bad_ref": ("Unknown reference '{ref}'.", "Referencia desconocida «{ref}»."),
    "bad_path": ("Linked file does not exist: {ref}.", "No existe el fichero enlazado: {ref}."),
    "req_uncovered": ("Requirement {id} is not cited by any block or contract.",
                      "El requisito {id} no lo cita ningún bloque ni contrato."),
    "block_no_contract": ("Block {id} has no contract.", "El bloque {id} no tiene contrato."),
    "min_gt_max": ("{param}: min ({min}) > max ({max}).", "{param}: mín ({min}) > máx ({max})."),
    "typ_out": ("{param}: typ ({typ}) outside min..max.", "{param}: típ ({typ}) fuera de mín..máx."),
    "proposed_no_derivation": ("{param}: proposed value without a derivation.",
                               "{param}: valor propuesto sin su cuenta (derivation)."),
    "open_issue": ("Open issue {id}: {title}", "Cuestión abierta {id}: {title}"),
    "issue_decision_missing": ("{id} points to decision {n}, which does not exist.",
                               "{id} apunta a la decisión {n}, que no existe."),
    "lifecycle": ("{mpn}: lifecycle is '{status}' (checked {date}).",
                  "{mpn}: ciclo de vida «{status}» (comprobado el {date})."),
    "lifecycle_stale": ("{mpn}: lifecycle last checked {date}, more than {days} days ago.",
                        "{mpn}: ciclo de vida comprobado por última vez el {date}, hace más de {days} días."),
    "unverified_values": ("{mpn}: {n} value(s) not verified against the datasheet: {ids}.",
                          "{mpn}: {n} valor(es) sin verificar contra el datasheet: {ids}."),
    "record_no_front_matter": ("No YAML front matter (--- ... ---).", "Sin cabecera YAML (--- ... ---)."),
    "decision_id_mismatch": ("File number {num} does not match id {id}.",
                             "El número del fichero ({num}) no coincide con el id ({id})."),
    "decision_superseded": ("Decision {id} is superseded but superseded_by is empty.",
                            "La decisión {id} está sustituida pero superseded_by está vacío."),
    "decision_superseded_by_missing": ("Decision {id}: superseded_by {n} does not exist.",
                                       "Decisión {id}: superseded_by {n} no existe."),
    "measurement_unplanned": ("Measurement {id} is not in measurements_planned.",
                              "La medida {id} no está en measurements_planned."),
    # ---- locks ------------------------------------------------------------
    "lock_drift": ("The approved {phase} contract changed since {date} ({by}). Propose the change "
                   "and have it re-approved (`hwd approve {phase}`):",
                   "El contrato aprobado de {phase} ha cambiado desde el {date} ({by}). Propón el cambio "
                   "y que se vuelva a aprobar (`hwd approve {phase}`):"),
    "lock_corrupt": ("{path}: sha256 does not match its snapshot (edited by hand?).",
                     "{path}: el sha256 no coincide con su instantánea (¿editado a mano?)."),
    "lock_unavailable": ("Cannot verify the {phase} lock: {why}.", "No se puede verificar el bloqueo de {phase}: {why}."),
    "upstream_stale": ("The {phase} phase was approved on {date} against an earlier {up} contract: the {up} "
                       "phase was approved again on {up_on} ({up_by}) with a different contract. Review the "
                       "{phase} against it and approve it again (`hwd approve {phase_id}`).",
                       "La fase de {phase} se aprobó el {date} contra un contrato de {up} que ha cambiado: "
                       "la fase de {up} se volvió a aprobar el {up_on} ({up_by}). Revisa la fase de {phase} "
                       "contra ese contrato y vuelve a aprobarla (`hwd approve {phase_id}`)."),
    "upstream_unapproved": ("The {phase} phase was approved on {date}, before the {up} phase was. Review it "
                            "against the approved {up} and approve it again (`hwd approve {phase_id}`).",
                            "La fase de {phase} se aprobó el {date}, antes que la fase de {up}. Revísala "
                            "contra la {up} aprobada y vuelve a aprobarla (`hwd approve {phase_id}`)."),
    "upstream_withdrawn": ("The {phase} phase was approved against an approval of the {up} phase that no "
                           "longer exists (its lock was removed).",
                           "La fase de {phase} se aprobó contra una aprobación de {up} que ya no existe "
                           "(se ha borrado su bloqueo)."),
    "upstream_legacy": ("This {phase} lock does not record which {up} contract it was approved against "
                        "(written by hwd 0.1.0). Approve the {phase} again to record it (`hwd approve {phase_id}`).",
                        "Este bloqueo de {phase} no dice contra qué contrato de {up} se aprobó (lo escribió "
                        "hwd 0.1.0). Vuelve a aprobar la fase para que quede registrado (`hwd approve {phase_id}`)."),
    "approve_downstream": ("The {phase} phase was approved against the previous {up} contract: review it and "
                           "approve it again (`hwd approve {phase_id}`).",
                           "La fase de {phase} se aprobó contra el contrato anterior de {up}: revísala y "
                           "vuelve a aprobarla (`hwd approve {phase_id}`)."),
    # ---- generated content -------------------------------------------------
    "render_stale": ("Generated block '{name}' is out of date: run `hwd render`.",
                     "El bloque generado «{name}» está desactualizado: ejecuta `hwd render`."),
    "render_error": ("Generated block '{name}': {err}", "Bloque generado «{name}»: {err}"),
    "render_unknown": ("unknown generator", "generador desconocido"),
    "render_unclosed": ("Unclosed generated block '{name}' (missing <!-- hwd:end -->).",
                        "Bloque generado «{name}» sin cerrar (falta <!-- hwd:end -->)."),
    "dfm_stale": ("{path} is out of date with the fab profile: run `hwd render`.",
                  "{path} no está al día con el perfil del fabricante: ejecuta `hwd render`."),
    "dfm_handwritten": ("{path} was not generated by hwd and would be overwritten: move it or delete it.",
                        "{path} no lo ha generado hwd y se sobrescribiría: muévelo o bórralo."),
    "dfm_rule_below": ("{key}: project rule {rule} mm is below the fab capability {cap} mm.",
                       "{key}: la regla del proyecto ({rule} mm) es menor que la capacidad del fabricante ({cap} mm)."),
    "dfm_invalid": ("KiCad does not load the generated rules {path}. KiCad ignores a rules file with a "
                    "syntax error without saying so, and the DRC would pass without them.",
                    "KiCad no carga las reglas generadas {path}. KiCad ignora sin avisar un fichero de reglas "
                    "con un error de sintaxis, y el DRC pasaría sin ellas."),
    "dfm_none": ("No fab profile ({path}): no design rules are generated.",
                 "Sin perfil de fabricante ({path}): no se generan reglas de diseño."),
    # ---- KiCad -------------------------------------------------------------
    "kicad_missing": ("kicad-cli not found: KiCad checks skipped.", "No se encuentra kicad-cli: se omiten las comprobaciones de KiCad."),
    "kicad_no_project": ("No KiCad project found (set cad.project in dossier.yaml): KiCad checks skipped.",
                         "No se encuentra el proyecto KiCad (indícalo en cad.project de dossier.yaml): se omiten sus "
                         "comprobaciones."),
    "kicad_no_project_at": ("No KiCad project at {path} yet: KiCad checks skipped.",
                            "Aún no hay proyecto KiCad en {path}: se omiten sus comprobaciones."),
    "kicad_project_elsewhere": ("No KiCad project at {expected}, but there is {found}. Move it to {expected}, or set "
                                "cad.project in dossier.yaml. KiCad checks skipped.",
                                "No hay proyecto KiCad en {expected}, pero sí {found}. Muévelo a {expected} o indícalo "
                                "en cad.project de dossier.yaml. Se omiten las comprobaciones de KiCad."),
    "dfm_unverified": ("Could not check that KiCad loads these rules: {err}",
                       "No se pudo comprobar que KiCad carga estas reglas: {err}"),
    "kicad_netlist_fail": ("Could not export the netlist: {err}", "No se pudo exportar la netlist: {err}"),
    "kicad_empty": ("The schematic has no components yet.", "El esquemático aún no tiene componentes."),
    "opt_no_parts": ("{opt}: state '{state}' but no parts listed.", "{opt}: estado «{state}» pero sin piezas en parts."),
    "opt_ref_missing": ("{opt}: {ref} is not in the schematic.", "{opt}: {ref} no está en el esquemático."),
    "opt_dnp_mismatch": ("{opt}: {ref} should be '{expected}' by default and is '{actual}' in the schematic.",
                         "{opt}: {ref} debería estar «{expected}» por defecto y en el esquemático está «{actual}»."),
    "part_mfr_mismatch": ("{ref}: Manufacturer '{got}' differs from {file} ('{exp}').",
                          "{ref}: Manufacturer «{got}» no coincide con {file} («{exp}»)."),
    "part_not_in_bom": ("{file}: on_board part {mpn} is not in the schematic.",
                        "{file}: la pieza {mpn} (on_board) no está en el esquemático."),
    "no_mpn": ("{n} component(s) without MPN: {refs}.", "{n} componente(s) sin MPN: {refs}."),
    "port_refdes_missing": ("Board port {id}: {ref} is not in the schematic.",
                            "Puerto de placa {id}: {ref} no está en el esquemático."),
    "sheet_missing": ("Block {id}: sheet '{sheet}' is not in the schematic.",
                      "Bloque {id}: la hoja «{sheet}» no está en el esquemático."),
    # ---- CLI ---------------------------------------------------------------
    "summary": ("{e} error(s), {w} warning(s), {i} note(s).", "{e} error(es), {w} aviso(s), {i} nota(s)."),
    "rendered": ("Updated: {files}", "Actualizado: {files}"),
    "render_clean": ("All generated content is up to date.", "Todo el contenido generado está al día."),
    "agent_refused": ("Approving a phase is for people: run `hwd approve` from your own terminal, outside the AI agent.",
                      "Aprobar una fase es cosa de personas: ejecuta `hwd approve` desde tu terminal, fuera del agente de IA."),
    "approve_no_terminal": ("`hwd approve` needs a person at an interactive terminal, and there is none here (AI agents run "
                            "commands without one). Run it yourself in a terminal.",
                            "`hwd approve` necesita una persona en una terminal interactiva, y aquí no la hay (los agentes "
                            "de IA ejecutan los comandos sin terminal). Ejecútalo tú en una terminal."),
    "approve_summary": ("You are about to approve the {phase} phase as {by}.",
                        "Vas a aprobar la fase {phase} como {by}."),
    "approve_first": ("This is its first approval.", "Es su primera aprobación."),
    "approve_changes": ("Changes since the last approval ({date}, {prev}):",
                        "Cambios desde la última aprobación ({date}, {prev}):"),
    "approve_confirm": ("Type '{phase}' to approve it", "Escribe «{phase}» para aprobarla"),
    "approve_cancelled": ("Not approved: the answer did not match.", "No se ha aprobado: la respuesta no coincide."),
    "approve_errors": ("Cannot approve with errors. Fix them first (`hwd check`).",
                       "No se puede aprobar con errores. Corrígelos primero (`hwd check`)."),
    "approve_open_issues": ("Open issues without a decision: {ids}. Close them with a decision or use --allow-open-issues.",
                            "Cuestiones abiertas sin decisión: {ids}. Ciérralas con una decisión o usa --allow-open-issues."),
    "approve_unsupported": ("Locking the {phase} phase is not supported in this version.",
                            "Bloquear la fase de {phase} no está soportado en esta versión."),
    "approve_needs_kicad": ("Approving the schematic needs kicad-cli and a schematic with components.",
                            "Aprobar el esquemático necesita kicad-cli y un esquemático con componentes."),
    "approved": ("Phase {phase} approved by {by}. Lock: {lock}. Review record: {record}.",
                 "Fase {phase} aprobada por {by}. Bloqueo: {lock}. Acta de revisión: {record}."),
    "no_changes": ("No changes since the approval.", "Sin cambios desde la aprobación."),
    "no_phase_approved": ("No phase is approved yet: nothing to compare.",
                          "Aún no hay ninguna fase aprobada: no hay nada que comparar."),
    "not_approved": ("Phase {phase} is not approved.", "La fase {phase} no está aprobada."),
    "created": ("Created {path}", "Creado {path}"),
    "init_next_kicad": ("Next: create the KiCad project as {pro}. In KiCad: File → New Project, go into cad/, name it "
                        "{board} and do not let KiCad create a new folder for it.",
                        "Siguiente paso: crea el proyecto KiCad como {pro}. En KiCad: Archivo → Nuevo proyecto, entra en "
                        "cad/, llámalo {board} y no dejes que KiCad cree una carpeta nueva para él."),
    "skipped_exists": ("Exists, left as is: {path}", "Ya existe, no se toca: {path}"),
    # ---- hook --------------------------------------------------------------
    "hook_locked": ("Blocked: this edit changes the {phase} contract approved by {by} on {date}:\n{diff}\n"
                    "Agents propose, people decide: write the proposal as a decision (`hwd new decision`) "
                    "and ask a person to apply it and re-approve the phase.",
                    "Bloqueado: esta edición cambia el contrato de {phase} aprobado por {by} el {date}:\n{diff}\n"
                    "Los agentes proponen y las personas deciden: escribe la propuesta como decisión "
                    "(`hwd new decision`) y pide a una persona que la aplique y vuelva a aprobar la fase."),
    "hook_generated": ("Blocked: the edit touches the generated block '{name}' in {file}. Change the source "
                       "data and run `hwd render`.",
                       "Bloqueado: la edición toca el bloque generado «{name}» de {file}. Cambia los datos de "
                       "origen y ejecuta `hwd render`."),
    "hook_generated_file": ("Blocked: {file} is generated by hwd. Change {source} and run `hwd render`.",
                            "Bloqueado: {file} lo genera hwd. Cambia {source} y ejecuta `hwd render`."),
    "hook_lockfile": ("Blocked: {file} is a phase lock. Only `hwd approve`, run by a person, writes it.",
                      "Bloqueado: {file} es un bloqueo de fase. Solo lo escribe `hwd approve`, ejecutado por una persona."),
}

LABELS: dict[str, tuple[str, str]] = {
    "generated_note": ("generated by hwd from {src}: do not edit by hand", "generado por hwd desde {src}: no editar a mano"),
    "id": ("ID", "ID"),
    "num": ("#", "#"),
    "requirement": ("Requirement", "Requisito"),
    "target": ("Target", "Valor objetivo"),
    "why": ("Why", "Por qué"),
    "parameter": ("Parameter", "Parámetro"),
    "min": ("Min", "Mín"),
    "typ": ("Typ", "Típ"),
    "max": ("Max", "Máx"),
    "unit": ("Unit", "Unidad"),
    "conditions": ("Conditions", "Condiciones"),
    "origin": ("Origin", "Origen"),
    "page": ("Page", "Pág."),
    "option": ("Option", "Opción"),
    "req_short": ("Req.", "Req."),
    "default": ("Default", "Por defecto"),
    "alternatives": ("Alternatives", "Alternativas"),
    "state": ("State", "Estado"),
    "used": ("Used", "Usada"),
    "never": ("never", "nunca"),
    "part": ("Part", "Pieza"),
    "manufacturer": ("Manufacturer", "Fabricante"),
    "datasheet": ("Datasheet", "Datasheet"),
    "lifecycle": ("Lifecycle", "Ciclo de vida"),
    "checked": ("Checked", "Comprobado"),
    "pin": ("Pin", "Pin"),
    "signal": ("Signal", "Señal"),
    "note": ("Note", "Nota"),
    "decision": ("Decision", "Decisión"),
    "status": ("Status", "Estado"),
    "date": ("Date", "Fecha"),
    "what": ("What", "Qué"),
    "closes": ("Closes", "Cierra"),
    "issue": ("Issue", "Cuestión"),
    "affects": ("Affects", "Afecta a"),
    "open": ("open", "abierta"),
    "phase": ("Phase", "Fase"),
    "approved_by": ("Approved by", "Aprobada por"),
    "rule": ("Rule", "Regla"),
    "fab": ("Fab", "Fabricante"),
    "project": ("Project", "Proyecto"),
    "kicad_constraint": ("KiCad constraint", "Restricción de KiCad"),
    "to_verify": ("(to verify)", "(a verificar)"),
    "system": ("System (end to end)", "Sistema (de extremo a extremo)"),
    "instances": ("instances", "instancias"),
    "board_ports": ("Board ports", "Puertos de la placa"),
    "planned": ("planned", "planificada"),
    "none": ("none", "ninguna"),
    # enums
    "origin.requirement": ("requirement", "requisito"),
    "origin.datasheet": ("datasheet", "datasheet"),
    "origin.proposed": ("proposed", "propuesto"),
    "origin.decision": ("decision", "decisión"),
    "origin.measurement": ("measurement", "medida"),
    "state.planned": ("planned", "planificada"),
    "state.in_schematic": ("in schematic", "en el esquemático"),
    "state.built": ("built", "fabricada"),
    "state.retired": ("retired", "retirada"),
    "lifecycle.active": ("active", "activo"),
    "lifecycle.nrnd": ("NRND (not recommended for new designs)", "NRND (no recomendado para diseños nuevos)"),
    "lifecycle.eol": ("end of life", "fin de vida"),
    "lifecycle.obsolete": ("obsolete", "obsoleto"),
    "lifecycle.unknown": ("unknown", "desconocido"),
    "decision.proposed": ("proposed", "propuesta"),
    "decision.accepted": ("accepted", "aceptada"),
    "decision.rejected": ("rejected", "rechazada"),
    "decision.superseded": ("superseded", "sustituida"),
    "result.pass": ("pass", "cumple"),
    "result.fail": ("fail", "no cumple"),
    "result.partial": ("partial", "parcial"),
    "result.info": ("informative", "informativa"),
    "phase.architecture": ("architecture", "arquitectura"),
    "phase.schematic": ("schematic", "esquemático"),
    "phase.layout": ("layout", "layout"),
    "phase_state.approved": ("approved", "aprobada"),
    "phase_state.drift": ("changed since approval", "modificada desde la aprobación"),
    "phase_state.review": ("approved, to review again: the {up} changed", "aprobada, a revisar: cambió la fase de {up}"),
    "phase_state.none": ("not approved", "sin aprobar"),
    "severity.error": ("error", "error"),
    "severity.warning": ("warning", "aviso"),
    "severity.info": ("note", "nota"),
}


def msg(lang: str, key: str, **kw) -> str:
    en, es = MESSAGES[key]
    return (es if lang == "es" else en).format(**kw)


def label(lang: str, key: str, **kw) -> str:
    if key not in LABELS:
        return key.split(".", 1)[-1]
    en, es = LABELS[key]
    return (es if lang == "es" else en).format(**kw)
