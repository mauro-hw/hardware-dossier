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
    "agent_refused_cmd": ("Approving and signing are for people: run `hwd {cmd}` from your own terminal, outside the AI agent.",
                          "Aprobar y firmar es cosa de personas: ejecuta `hwd {cmd}` desde tu terminal, fuera del agente de IA."),
    "no_terminal": ("`hwd {cmd}` needs a person at an interactive terminal, and there is none here (AI agents run "
                    "commands without one). Run it yourself in a terminal.",
                    "`hwd {cmd}` necesita una persona en una terminal interactiva, y aquí no la hay (los agentes "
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
    # ---- sheets
    "sheets_no_project": ("No KiCad project yet: create it first (see cad.project in dossier.yaml).",
                          "Aún no hay proyecto de KiCad: créalo primero (mira cad.project en dossier.yaml)."),
    "sheets_unreadable": ("Cannot read the schematic: {err}", "No se puede leer el esquemático: {err}"),
    "sheets_open_in_kicad": ("Close these in KiCad first, or it will write over the changes when you save: {files}",
                             "Ciérralos antes en KiCad, o al guardar escribirá encima de los cambios: {files}"),
    "sheets_added": ("Sheet {sheet} added to {root}.", "Hoja {sheet} añadida a {root}."),
    "sheets_pin_added": ("Pin {pin} added to sheet {sheet}.", "Pin {pin} añadido a la hoja {sheet}."),
    "sheets_file_created": ("Created {file}: draw the block there.", "Creado {file}: dibuja ahí el bloque."),
    "sheets_label_added": ("Hierarchical label {label} added to {file}.",
                           "Etiqueta jerárquica {label} añadida a {file}."),
    "sheets_extra_sheet": ("Sheet {sheet} is not in the architecture: left as it is.",
                           "La hoja {sheet} no está en la arquitectura: se deja como está."),
    "sheets_extra_pin": ("Pin {pin} of sheet {sheet} is not a port in the architecture: left as it is.",
                         "El pin {pin} de la hoja {sheet} no es un puerto de la arquitectura: se deja como está."),
    "sheets_other_file": ("Sheet {sheet} uses {have}, not {want}: left as it is.",
                          "La hoja {sheet} usa {have}, no {want}: se deja como está."),
    "sheets_skipped": ("Not drawn, because they name a whole block or connector and not a port or pin: {refs}.",
                       "Sin dibujar, porque nombran un bloque o conector entero y no un puerto o pin: {refs}."),
    "sheets_conflict": ("One net with several names ({names}): labelled {used}.",
                        "Una red con varios nombres ({names}): etiquetada {used}."),
    "sheets_nothing": ("The schematic already has every block, port and connector: nothing to add.",
                       "El esquemático ya tiene todos los bloques, puertos y conectores: nada que añadir."),
    "sheets_dry_run": ("Nothing written (--dry-run).", "No se ha escrito nada (--dry-run)."),
    "sheets_done": ("Written. Open {root} in KiCad: move the sheets if the diagram reads badly; hwd sheets keeps "
                    "them where you leave them.",
                    "Escrito. Abre {root} en KiCad: mueve las hojas si el diagrama se lee mal; hwd sheets las "
                    "deja donde las pongas."),
    "sheet_not_in_architecture": ("Sheet {sheet} of the root schematic is not a block of the architecture.",
                                  "La hoja {sheet} del esquemático raíz no es un bloque de la arquitectura."),
    "sheet_pin_not_a_port": ("Pin {pin} of sheet {sheet} is not a port of the block in the architecture.",
                             "El pin {pin} de la hoja {sheet} no es un puerto del bloque en la arquitectura."),
    "sheets_missing": ("The root schematic lacks what the architecture added: {what}. `hwd sheets` adds it.",
                       "Al esquemático raíz le falta lo que añadió la arquitectura: {what}. `hwd sheets` lo añade."),
    # ---- signatures
    "no_signing_key": ("No signing key on this machine: create one with `hwd key new`, or use one you have with "
                       "`hwd key use <file>`.",
                       "No hay clave de firma en esta máquina: crea una con `hwd key new`, o usa una que tengas con "
                       "`hwd key use <archivo>`."),
    "key_error": ("Signing key {file}: {err}", "Clave de firma {file}: {err}"),
    "key_no_passphrase": ("The key {file} has no passphrase, and hwd signs only with keys protected by one. "
                          "Add one with `ssh-keygen -p -f {file}`.",
                          "La clave {file} no tiene frase de paso, y hwd solo firma con claves protegidas con una. "
                          "Pónsela con `ssh-keygen -p -f {file}`."),
    "key_exists": ("{file} already exists: use it with `hwd key use {file}`.",
                   "{file} ya existe: úsala con `hwd key use {file}`."),
    "key_ready": ("Signing with {file} ({fp}).", "Firmas con {file} ({fp})."),
    "key_trusted": ("This machine now trusts the owner key {fp}.", "Esta máquina confía ahora en la clave de owner {fp}."),
    "bad_fingerprint": ("'{fp}' is not a key fingerprint (SHA256:…).", "«{fp}» no es una huella de clave (SHA256:…)."),
    "not_in_people": ("Your key ({fp}) is not in {people}. Send your public key (`hwd key show`) to an owner of the "
                      "dossier so they add you.",
                      "Tu clave ({fp}) no está en {people}. Envía tu clave pública (`hwd key show`) a un owner del "
                      "dossier para que te añada."),
    "sign_failed": ("Not signed: {err}", "No se ha firmado: {err}"),
    "sign_needs_people": ("This dossier has no {people}: set up signatures first with `hwd people init`.",
                          "Este dossier no tiene {people}: prepara las firmas primero con `hwd people init`."),
    "sign_errors": ("Cannot sign with errors. Fix them first (`hwd check`).",
                    "No se puede firmar con errores. Corrígelos primero (`hwd check`)."),
    "sign_summary": ("You are about to sign the {phase} phase as its author, {by}: this design is yours and ready "
                     "for review.",
                     "Vas a firmar la fase {phase} como su autor, {by}: este diseño es tuyo y está listo para "
                     "revisar."),
    "sign_now": ("ssh-keygen asks for the passphrase of your key ({fp}).",
                 "ssh-keygen te pide la frase de paso de tu clave ({fp})."),
    "signed_author": ("Signed: {by} is an author of this design of the {phase} phase ({file}). A reviewer closes the "
                      "phase with `hwd approve {phase}`.",
                      "Firmado: {by} es autor de este diseño de la fase {phase} ({file}). Un revisor cierra la "
                      "fase con `hwd approve {phase}`."),
    "approve_needs_by": ("Say who approves with --by \"Your Name\", or set up signatures with `hwd people init`.",
                         "Indica quién aprueba con --by \"Tu Nombre\", o prepara las firmas con `hwd people init`."),
    "approve_by_mismatch": ("Your key is {me}'s in people.yaml, not {by}'s.",
                            "Tu clave es la de {me} en people.yaml, no la de {by}."),
    "approve_no_author": ("No author has signed this design of the {phase} phase: its author signs it first with "
                          "`hwd sign {phase}` (again, if it changed after they signed).",
                          "Ningún autor ha firmado este diseño de la fase {phase}: su autor lo firma primero con "
                          "`hwd sign {phase}` (otra vez, si cambió después de firmarlo)."),
    "approve_self_review": ("{by} is an author of this design, and this dossier does not allow reviewing your own "
                            "work (self_review: false in people.yaml).",
                            "{by} es autor de este diseño, y este dossier no permite revisar tu propio trabajo "
                            "(self_review: false en people.yaml)."),
    "approve_write_record": ("Created the review record {record}. Write your review there (it is what you sign), "
                             "then run `hwd approve {phase}` again.",
                             "Creada el acta de revisión {record}. Escribe ahí tu revisión (es lo que firmas) y "
                             "vuelve a ejecutar `hwd approve {phase}`."),
    "approve_summary_signed": ("You are about to approve the {phase} phase as its reviewer, {by}. Signed by its "
                               "authors: {authors}.",
                               "Vas a aprobar la fase {phase} como su revisor, {by}. Firmada por sus autores: "
                               "{authors}."),
    "approve_sign_now": ("Your signature covers this design and the review record {record}. ssh-keygen asks for the "
                         "passphrase of your key ({fp}).",
                         "Tu firma cubre este diseño y el acta de revisión {record}. ssh-keygen te pide la frase "
                         "de paso de tu clave ({fp})."),
    "people_exists": ("{people} already exists: add people with `hwd people add`, or edit it and have an owner sign "
                      "it again with `hwd people sign`.",
                      "{people} ya existe: añade personas con `hwd people add`, o edítalo y que un owner lo firme "
                      "otra vez con `hwd people sign`."),
    "bad_person_id": ("'{id}' is not a valid id: lowercase letters, digits and . _ - /, e.g. mau.",
                      "«{id}» no es un id válido: minúsculas, números y . _ - /, p. ej. mau."),
    "people_created": ("Created {people}: {id} is its owner and first person. Commit it. Others trust it by pinning "
                       "your key: `hwd key trust {fp}` on their machine, and HWD_TRUSTED_KEYS={fp} in CI.",
                       "Creado {people}: {id} es su owner y primera persona. Haz commit. Los demás confían en él "
                       "fijando tu clave: `hwd key trust {fp}` en su máquina, y HWD_TRUSTED_KEYS={fp} en el CI."),
    "people_not_owner_me": ("Your key ({fp}) is not an owner's in people.yaml: only an owner signs it.",
                            "Tu clave ({fp}) no es de un owner en people.yaml: solo un owner lo firma."),
    "people_signed": ("{people} signed by {id}.", "{people} firmado por {id}."),
    "people_added": ("Added {id} to {people}, signed by {by}.", "Añadido {id} a {people}, firmado por {by}."),
    "person_exists": ("{id} is already in people.yaml.", "{id} ya está en people.yaml."),
    "key_in_use": ("That key is already {id}'s in people.yaml.", "Esa clave ya es de {id} en people.yaml."),
    "whoami_key": ("Key: {file} ({fp}), passphrase: {protected}.", "Clave: {file} ({fp}), frase de paso: {protected}."),
    "whoami_no_people": ("This dossier does not use signatures ({people} does not exist).",
                         "Este dossier no usa firmas (no existe {people})."),
    "whoami_person": ("In this dossier you are {id} ({name}), {role}.", "En este dossier eres {id} ({name}), {role}."),
    "whoami_not_listed": ("Your key is not in {people}.", "Tu clave no está en {people}."),
    "whoami_trusted": ("Owner keys this machine trusts: {keys}.", "Claves de owner en las que confía esta máquina: {keys}."),
    "signatures_unverified": ("ssh-keygen was not found: signatures are not checked.",
                              "No se encuentra ssh-keygen: no se comprueban las firmas."),
    "people_owner_missing": ("Owner {id} is not in the people list.", "El owner {id} no está en la lista de personas."),
    "people_unsigned": ("people.yaml is not signed: an owner signs it with `hwd people sign`.",
                        "people.yaml no está firmado: un owner lo firma con `hwd people sign`."),
    "signature_invalid": ("The {role} signature of {by} is not valid: {why}.",
                          "La firma de {role} de {by} no es válida: {why}."),
    "people_not_owner": ("people.yaml is signed by {by}, who is not one of its owners.",
                         "people.yaml lo firma {by}, que no es uno de sus owners."),
    "people_changed": ("people.yaml changed after {by} signed it on {date}: an owner signs it again with "
                       "`hwd people sign`.",
                       "people.yaml cambió después de que {by} lo firmara el {date}: un owner lo firma otra vez con "
                       "`hwd people sign`."),
    "people_owner_untrusted": ("people.yaml is signed by {by} with a key this machine does not trust ({fp}). If the "
                               "owner or their key changed, check it with them and run `hwd key trust {fp}` (in CI, "
                               "add it to HWD_TRUSTED_KEYS).",
                               "people.yaml lo firma {by} con una clave en la que esta máquina no confía ({fp}). Si "
                               "cambió el owner o su clave, compruébalo con esa persona y ejecuta `hwd key trust {fp}` "
                               "(en el CI, añádela a HWD_TRUSTED_KEYS)."),
    "people_owner_not_pinned": ("This machine does not trust any owner key yet, so a replaced people.yaml would go "
                                "unnoticed. Check {fp} with {by} and run `hwd key trust {fp}` (in CI, set "
                                "HWD_TRUSTED_KEYS).",
                                "Esta máquina aún no confía en ninguna clave de owner, así que no notaría un "
                                "people.yaml sustituido. Comprueba {fp} con {by} y ejecuta `hwd key trust {fp}` (en "
                                "el CI, define HWD_TRUSTED_KEYS)."),
    "signature_other": ("The {role} signature of {by} is for something else, not for this lock of the {phase} phase.",
                        "La firma de {role} de {by} es de otra cosa, no de este bloqueo de la fase {phase}."),
    "signatures_without_people": ("Signatures, but no {people} to check them against.",
                                  "Hay firmas, pero no hay {people} con el que comprobarlas."),
    "lock_unsigned": ("The {phase} phase was approved without signatures, but this dossier uses them: its author "
                      "signs it (`hwd sign {phase}`) and a reviewer approves it again.",
                      "La fase {phase} se aprobó sin firmas, pero este dossier las usa: su autor la firma "
                      "(`hwd sign {phase}`) y un revisor la aprueba otra vez."),
    "lock_no_author": ("No author signature in this lock of the {phase} phase.",
                       "No hay firma de autor en este bloqueo de la fase {phase}."),
    "lock_no_reviewer": ("This lock of the {phase} phase needs exactly one reviewer signature.",
                         "Este bloqueo de la fase {phase} necesita exactamente una firma de revisor."),
    "lock_authors_differ": ("The authors that {by} signed as reviewed are not the authors whose signatures are in "
                            "the lock.",
                            "Los autores que {by} firmó como revisados no son los autores cuyas firmas están en el "
                            "bloqueo."),
    "record_changed": ("The review record {record} changed after {by} signed it on {date}: restore it from git, or "
                       "approve the phase again.",
                       "El acta de revisión {record} cambió después de que {by} la firmara el {date}: recupérala "
                       "de git, o aprueba la fase otra vez."),
    "self_reviewed": ("{by} reviewed their own design of the {phase} phase, which people.yaml no longer allows "
                      "(self_review: false).",
                      "{by} revisó su propio diseño de la fase {phase}, y people.yaml ya no lo permite "
                      "(self_review: false)."),
    "hook_signature_file": ("Blocked: {file} holds signatures. Only `hwd` writes it, run by a person "
                            "(`hwd sign`, `hwd approve`, `hwd people`).",
                            "Bloqueado: {file} contiene firmas. Solo lo escribe `hwd`, ejecutado por una persona "
                            "(`hwd sign`, `hwd approve`, `hwd people`)."),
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
    "yes": ("yes", "sí"),
    "no": ("no", "no"),
    "owner": ("owner", "owner"),
    "person": ("person", "persona"),
    "sigwhy.malformed": ("incomplete entry", "entrada incompleta"),
    "sigwhy.mismatch": ("its fields differ from what was signed", "sus campos no coinciden con lo firmado"),
    "sigwhy.unknown_key": ("the key is not that person's in people.yaml", "la clave no es de esa persona en people.yaml"),
    "sigwhy.bad_signature": ("it does not verify: changed after signing, or made outside the key's dates",
                             "no se verifica: cambió después de firmarse, o se hizo fuera de las fechas de la clave"),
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
