# Hardware Dossier — specification v0.1

This document says what a dossier contains and what `hwd` checks. The JSON Schemas printed by
`hwd schema <kind>` are the normative definition of each file; this text explains them.

Conventions: keys are English; the text inside a dossier may be in any language (`language` in
`dossier.yaml` picks the language of generated text: `en` or `es`). Numbers use a decimal point and
carry their unit in a separate `unit` key. Quote hashes and anything YAML could read as a number or
a date you want as text.

## 1. Layout

```
my-board/
├── dossier.yaml                 project map (required)
├── README.md                    what it is, status (may contain generated blocks)
├── AGENTS.md                    rules for AI agents
├── architecture/
│   ├── requirements.yaml        requirements R1…Rn (required)
│   └── architecture.yaml        blocks, ports, contracts, open issues, measurement plan (required)
├── decisions/NNNN-title.md      decision records, YAML front matter
├── options/options.yaml         alternatives built into the design
├── parts/<MPN>.yaml             part cards
├── dfm/fab-profile.yaml         fab capabilities → generated KiCad rules
├── measurements/YYYY-MM-DD-title.md   bench sessions, YAML front matter
├── reviews/                     <phase>.lock.yaml (written by `hwd approve`) and review records
├── releases/                    one per fabrication run (v0.2)
├── cad/                         the KiCad project (<board>.kicad_pro…); cad/lib/ for project libraries
└── docs/                        free narrative (theory, notes), may contain generated blocks
```

Any path can be moved with `paths:` in `dossier.yaml` (keys: `requirements`, `architecture`,
`decisions`, `options`, `parts`, `dfm_profile`, `dfm_generated`, `measurements`, `reviews`,
`releases`, `cad`, `docs`, `agents`). v0.1 handles one board per dossier.

The KiCad project is `cad.project` in `dossier.yaml`. `hwd init` puts it directly in `cad/`
(`cad/<board>.kicad_pro`); a subfolder (`cad/<board>/<board>.kicad_pro`) works as well. Without
`cad.project`, `hwd` uses the only `.kicad_pro` in `cad/`, or else the only one in a subfolder of it.

```yaml
# dossier.yaml
dossier: "0.1"
project: radar-doppler-24ghz
title: Radar Doppler 24 GHz
language: es
board: if-amp
cad: {tool: kicad, project: cad/if-amp/if-amp.kicad_pro}
kicad: {require_mpn: true}   # warn about fitted components without MPN (default true)
paths: {}
```

## 2. Requirements

`architecture/requirements.yaml`: a list of `{id, title, value, why, refs}`. `id` is `R<n>` with an
optional letter (`R6a`). `title` and `value` are part of the architecture contract (§6); `why` and
`refs` (paths in the repository) are not.

## 3. Architecture

`architecture/architecture.yaml` splits the board into blocks and states what each one guarantees.

- `board_ports`: what the board promises outwards: `{id, name, refdes?, pins?, source?, contract?, contract_ref?}`.
  `refdes` is checked against the schematic.
- `blocks`: `{id, name, purpose?, instances?, requirements?, sheet?, ports?, contract, notes?}`.
  `instances` (e.g. `[I, Q]`) declares identical copies. `sheet` names the schematic sheet that
  implements the block (checked). `ports`: `{id, direction: in|out|inout|power, net?, from?, to?}`.
- `system`: contract items that hold end to end.
- `connections`: `{from, to, net?}`.
- `open_issues`: `{id: ISSUE-<n>, title, detail?, options?, blocks?, decision: <n>|null}`. `null` is open.
- `measurements_planned`: `{id: M<n>, what, closes: [refs]}`.

### Contract items

```yaml
- param: noise_rti          # [a-z][a-z0-9_]*
  max: 10                   # min / typ / max / value (number or text), at least one
  unit: nV/√Hz
  tolerance: 0.5            # optional, in `unit`, or a text such as "10%"
  settings: [60, 70, 80]    # optional, selectable values
  conditions: f = 500 Hz
  origin: proposed          # requirement | datasheet | proposed | decision | measurement
  source: [R4, part:K-LC2#if_noise]
  derivation: The working that gives the number (expected when origin is proposed).
  verify: [simulation, measurement:M1]
```

`origin` is provenance, not status: approving the phase accepts every item, whoever proposed it.

## 4. Options, parts, DFM

- `options/options.yaml`: `{id: OPT-<n>, title, requirement, state: planned|in_schematic|built|retired,
  parts: [{ref, default: fitted|dnp}], parts_planned?, default, alternatives?, why, costs?,
  constraints?, mechanism_candidates?, how_to_switch?, affects?, used: [{release, setting, date?, note?}]}`.
  From `in_schematic` on, every `ref` must exist in the schematic with the declared default population.
- `parts/<MPN>.yaml`: `part` (manufacturer, mpn, placement `on_board|off_board`), `datasheet` (url,
  revision, retrieved, sha256 of the exact PDF read), `lifecycle` (status `active|nrnd|eol|obsolete|unknown`,
  checked), `values` (`{id, parameter, min/typ/max, unit, conditions, page, verified, used_by}`),
  `pinout`, `notices`, `alternates`. The PDF itself need not be committed. A status other than
  `active` is a warning; a lifecycle check older than 180 days is a warning.
- `dfm/fab-profile.yaml`: `fab` (name, process, url, retrieved), `units: mm`, `capabilities`
  (the fab's minimums) and optional `rules` (the project's own, which must not be below the fab's).
  Keys: `track_width_min`, `clearance_min`, `hole_min`, `via_hole_min`, `via_diameter_min`,
  `annular_ring_min`, `hole_to_hole_min`, `copper_to_hole_min`, `copper_to_edge_min`,
  `silk_text_height_min`, `silk_text_thickness_min`. The key names follow the spirit of
  CircuitData's capabilities; an importer is planned.

`hwd render` writes `<board>.kicad_dru` next to the KiCad project (KiCad reads custom rules only
from the project folder), marked `# hwd:generated`. A rules file without that mark is never overwritten.
**KiCad ignores a rules file with a syntax error without any message**, and the DRC then passes
without the rules; `hwd check` therefore loads the generated rules on a canary board together with
a rule that must fire, and reports an error if it does not.

## 5. Records

Markdown files with YAML front matter:

| Kind | File | Front matter |
|---|---|---|
| Decision | `decisions/NNNN-title.md` | `id` (= NNNN), `title`, `status: proposed\|accepted\|rejected\|superseded`, `date`, `supersedes?`, `superseded_by?`, `affects?` |
| Measurement | `measurements/YYYY-MM-DD-title.md` | `id` (an `M<n>` of the plan), `title`, `date`, `closes?`, `result: pass\|fail\|partial\|info`, `instruments?` |
| Review | `reviews/YYYY-MM-DD-<phase>.md` | `phase`, `date`, `reviewers`, `result: approved\|changes_requested` |

`hwd new decision "Title"` and `hwd new measurement "Title" --id M1` create them from templates.

## 6. Phases and locks

Phases: `architecture → schematic → layout`. A person closes a phase with
`hwd approve <phase> --by <name>`, which:

1. refuses to run inside an AI agent (`CLAUDECODE`, `CODEX_THREAD_ID`, `AI_AGENT`… set) or without
   an interactive terminal (stdin and stdout), and, before writing anything, shows what is about to
   be locked and asks the person to type the phase name — a guard against mistakes, not a security
   boundary;
2. refuses if `hwd check` has errors — except the drift of the phase being approved and the
   "review again" flags on it and on the phases below, which approving is meant to settle — and,
   for the architecture, if there are open issues (unless `--allow-open-issues`);
3. writes `reviews/<phase>.lock.yaml` with a *snapshot* of the phase contract, its sha256, the
   snapshot `format`, the history of earlier approvals and, for a phase that is designed against
   another one, which approval of it this one stands on (`upstream`: phase, sha256, by, date); and a
   review record if none is given.

What a snapshot holds ("lock the contract, not the drawing"):

| Phase | Locked | Free |
|---|---|---|
| architecture | requirement `title`/`value`; ports, pins, refdes and contract items of board ports; blocks' instances, ports and contract items (min/typ/max/value/unit/tolerance/settings/conditions/items); system contract; connections | names, purpose, derivations, notes, sources, origin, open issues, measurement plan |
| schematic | per component: value, footprint, MPN, manufacturer, DNP; nets and their pins¹ | symbol positions, wires' geometry, sheets' layout, text |
| layout | not locked in v0.1 | |

`hwd check` recomputes each snapshot and prints a semantic diff
(`blocks.ldo.contract.i_out.min: 150 → 200`). Re-approving accepts the change and keeps the
previous approval in `history`.

¹ A net with a label keeps its name. A net without one is identified by its first pin in natural
order (`net@R1.2`), not by the name KiCad makes up for it (`Net-(R1-Pad2)`, which changes with the
KiCad version, a pin renamed in the library…). The diff matches unlabelled nets by their shared
pins and lists what a net gained or lost (`nets.GND: +C9.2 −C2.2`). Locks written by hwd 0.1.0
(format 1, every net by its KiCad name) are compared in their own format until approved again.

**Phases below depend on phases above.** `schematic` is designed against `architecture` (and
`layout` against `schematic`). When the phase above is approved again *with a different contract*,
the approval below no longer stands: `hwd check` reports it as an error, `hwd approve` says so, and
the `phases` block shows it, until a person reviews the phase below and approves it again.
Approving the phase above again with the same contract (prose, a new review record) changes nothing
below, because the contract digest is the same. A phase approved before the one above it, or a lock
written by hwd 0.1.0 that does not record it, is a warning.

## 7. Generated blocks

```markdown
<!-- hwd:begin requirements -->
<!-- hwd:end -->
```

Text between the marks is rewritten by `hwd render`; text outside belongs to people. Generators:
`requirements`, `contracts [block…|system]`, `options`, `parts`, `part-values <stem> [id,id…]`,
`part-pinout <stem>`, `decisions`, `measurements`, `open-issues`, `phases`, `dfm-rules`.
`hwd check` reports blocks that are out of date.

## 8. References

| Form | Points to |
|---|---|
| `R3`, `R6a` | requirement |
| `OPT-01`, `ISSUE-02`, `M1` / `measurement:M1`, `decision:2` | option, open issue, measurement, decision |
| `part:K-LC2`, `part:K-LC2#vcc` | part card, one of its values |
| `system.<param>`, `board_ports.<id>[.<pin>]` | system contract, board port |
| `<block>`, `<block>.<param\|port>`, `<block>[I].<port>`, `<block>[x].<port>` | block, item, instance (x: each) |
| `simulation`, `inspection:layout`, `inspection:schematic` | verification methods |
| `path/to/file.md#anchor` | a file in the repository |

## 9. What `hwd check` verifies

Errors make it exit with 1; `--strict` also fails on warnings; `--no-kicad` skips KiCad.

- every file against its schema, with file and line;
- unique ids; every reference resolves; decision numbers match their file names;
- every requirement is cited by a block or contract (warning); min ≤ typ ≤ max;
- open issues (note) and their decisions; parts' lifecycle; unverified datasheet values (note);
- generated blocks and rules are up to date; the rules load in KiCad;
- with kicad-cli: options' refs and default population, part cards against the schematic's MPN and
  manufacturer, fitted components without MPN, board ports' refdes, blocks' sheets;
- approved phases against their locks, and against the current approval of the phase above.

## 10. Agents

`AGENTS.md` states the rules. For Claude Code, `hwd hook claude` is a PreToolUse hook
(`hwd init --claude` writes it into `.claude/settings.json`). It simulates each Edit/Write/MultiEdit
and denies it if the result changes an approved contract, a generated block or a generated rules
file, or writes a lock; it denies `hwd approve` and shell writes to lock files. It fails open (an
internal error never blocks the agent): `hwd check` in CI is the backstop.
