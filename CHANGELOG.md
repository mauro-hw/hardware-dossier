# Changelog

What changes for the people who **use** `hwd` and the dossier format, version by version — not
what changed in the code. The format follows [Keep a Changelog](https://keepachangelog.com/);
versions follow [Semantic Versioning](https://semver.org/), so while the version starts with 0,
anything may still change. Each version says what it was tested on; the full picture is in
[COMPATIBILITY.md](COMPATIBILITY.md).

## [Unreleased]

### Added

- **`hwd sheets`** draws the architecture as the root sheet of a hierarchical KiCad schematic (see
  SPEC §3). It draws a sheet per block (per instance), an `external_ports` sheet for the connectors,
  a sheet pin per port, and a label with the net on each pin, so the blocks connect as the
  architecture says. It creates each sheet's file with a hierarchical label per port. After that it
  only adds what is missing, and never moves or deletes what was changed in KiCad. `hwd check`
  reports sheets and pins that are not in the architecture, and what the architecture added since.
- **Signatures** (optional; see SPEC §6). A dossier with a `people.yaml` lists who may sign, by a
  short id and their SSH public keys, and its owners, who decide the policy and sign the list.
  Then a phase is closed by two signatures. The author runs `hwd sign <phase>` ("this design is
  mine and ready for review"). The reviewer writes the review record and runs `hwd approve
  <phase>`, which refuses unless an author signed exactly this design, and signs the design, the
  record and the authors it reviewed. Signatures use `ssh-keygen -Y` with a key file protected by a
  passphrase, asked every time: no ssh-agent, and keys without a passphrase are refused.
- `hwd check` verifies every signature, and that `people.yaml` is signed by an owner whose key this
  machine trusts (`hwd key trust <fingerprint>`, or `HWD_TRUSTED_KEYS` in CI). With `people.yaml`,
  a lock without valid signatures, and a review record changed after it was signed, are errors.
- New commands: `hwd sign`, `hwd people init|add|sign`, `hwd key new|use|show|trust`, and
  `hwd whoami`, which finds who you are in the dossier from your key.
- The Claude Code guard also denies `hwd sign`, `hwd people`, `hwd key new|use|trust`, and writes
  to `people.yaml` and `reviews/*.authors.yaml`. `AGENTS.md` says so.

### Changed

- **`hwd init` leaves a dossier that passes `hwd check` straight away.** It fills the generated
  blocks of the files it creates, so you no longer need `hwd render` first. Files that were already
  there are still left as they are.
- **`hwd init` also writes** a `README.md` with the phases and requirements blocks, a `.gitignore`
  for KiCad's backups, locks and caches, and the `dfm/` and `docs/` folders. With `--ci github`, it
  also writes a GitHub Actions workflow that runs `hwd check`, pinned to the `hwd` release that
  created it.
- **The KiCad project goes directly in `cad/`** (`cad/<board>.kicad_pro`) in new dossiers, without
  a subfolder named after the board. Existing dossiers keep working: `cad.project` in
  `dossier.yaml` still says where the project is, and a subfolder is still found when it is not set.
  `hwd init` tells you where to create the project in KiCad.
- **`hwd check` says where it looks for the KiCad project.** If there is one somewhere else in the
  repository (KiCad may create it at the root), it is a warning that names it.
- When KiCad cannot load the board used to verify the design rules, `hwd check` now says that the
  rules could not be checked, instead of a message about the netlist.
- `hwd diff` says so when no phase is approved yet, instead of printing nothing.

## [0.1.2] - 2026-12-15

### Added

- **[COMPATIBILITY.md](COMPATIBILITY.md)**: what `hwd` has been tested with, in CI and by hand,
  and how well each AI agent is kept in line. It also lists what has not been tested yet.
- An issue form, **Tested in my environment**, to report where `hwd` worked or did not.

### Changed

- **`hwd approve` asks you to confirm, at a terminal.** It shows what you are about to lock (the
  changes since the last approval, or that it is the first one) and asks you to type the phase name.
  It refuses to run without an interactive terminal: AI agents run commands without one, so this
  stops them whatever variables they set.
- **Codex is recognised on Linux.** There it does not set `CODEX_SANDBOX`, so `hwd approve` ran
  inside it. `hwd` now also looks for `CODEX_THREAD_ID` and `CODEX_TOOL_CALL_ID`.
- CI also runs on Python 3.11, 3.14 and 3.15, and with KiCad 9 next to KiCad 10.

### Fixed

- **Design rules are verified with KiCad 9 too.** To check that KiCad really loads the generated
  rules, `hwd` runs them on a small test board. That board was saved by KiCad 10, so KiCad 9 could
  not open it, and `hwd check` only showed a warning. The board is now in KiCad 9 format, which
  KiCad 10 also reads.

### Upgrading from 0.1.1

- A script that ran `hwd approve` without a terminal (piping the answer in, for example) is now
  refused. Approving is meant to be done by a person, at a terminal.
- Generated `.kicad_dru` files carry the `hwd` version in their header, so `hwd check` reports
  them as out of date until you run `hwd render` once.

### Tested

- CI: Python 3.10 to 3.15 on Ubuntu without KiCad; KiCad 9.0.9 and 10.0.9 in the `kicad/kicad`
  images.
- By hand: Fedora 45, Python 3.15.2. `hwd approve` at a terminal (the confirmation, and a wrong
  answer), and inside Codex 0.177.4, where it was refused both because of Codex's variables and,
  without them, because there is no terminal. Details in [COMPATIBILITY.md](COMPATIBILITY.md).

## [0.1.1] - 2026-12-15

### Changed

- **Approving the architecture again with a different contract sends the schematic back to
  review.** `hwd check` shows it as an error until someone reviews the schematic and approves it
  again; `hwd approve`, `hwd diff` and the phases table say so too. Approving the architecture
  again with the *same* contract (only the prose or the review record changed) does not affect
  the schematic.
- **Nets without a label no longer depend on the name KiCad gives them.** They are identified by
  their first pin (`net@R1.2`) instead of `Net-(R1-Pad2)`, so upgrading KiCad or renaming a pin in
  a library no longer looks like a change to an approved schematic.
- **Net changes are shorter to read.** A diff lists only the pins a net gained or lost
  (`nets.GND: +C9.2 −C2.2`) instead of printing the whole list twice.

### Upgrading from 0.1.0

- Existing locks keep working and nothing shows up as changed.
- `hwd check` warns that a schematic lock does not record which architecture it was approved
  against. Approve the schematic again (`hwd approve schematic --by <name>`) to record it.
- Generated `.kicad_dru` files carry the `hwd` version in their header, so `hwd check` reports
  them as out of date until you run `hwd render` once.

### Tested

- CI: Python 3.10, 3.12 and 3.13 on Ubuntu without KiCad; KiCad 10.0 in the `kicad/kicad` image.
- By hand: Fedora 45, Python 3.15.2, KiCad 10.0.9. `init`, `render`, `check` and `status` on a new
  dossier with an empty KiCad project. Details in [COMPATIBILITY.md](COMPATIBILITY.md).

## [0.1.0] - 2026-12-14

The first version: from a specification idea to a tool.

### Added

- `SPEC.md` and JSON Schemas for every file of a dossier (`hwd schema <kind>`).
- `hwd check`: file formats (with file and line), ids, references between files, requirement
  coverage, contract values (min ≤ typ ≤ max), parts' lifecycle, generated content, design rules
  and the KiCad project.
- **Phase locks.** `hwd approve architecture|schematic --by <name>` freezes the contract of a
  phase — not the drawing — and `hwd check` / `hwd diff` show what changed since, in plain terms
  (`blocks.ldo.contract.i_out.min: 150 → 200`). It refuses to run inside an AI agent.
- **Generated blocks** inside hand-written Markdown (`hwd render`): requirements, contracts,
  options, parts, decisions, measurements, open issues, phases and design rules.
- **Design rules for KiCad** generated from the fab profile, and checked to really load in KiCad
  (KiCad silently ignores a rules file with a syntax error).
- **KiCad checks** (KiCad 9 or 10): options against what is fitted, MPN and manufacturer against
  the part cards, board ports and sheets.
- **A guard for Claude Code** that stops an agent from changing an approved contract, a generated
  file or a lock.
- `hwd init`, `hwd new decision|measurement` and `hwd status`, with templates in English and
  Spanish.
- An example dossier: `examples/usb-ldo` (USB 5 V → 3.3 V LDO).
