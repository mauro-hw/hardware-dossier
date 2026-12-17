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
├── people.yaml                  who may sign, and the owners (optional: see §6, Signatures)
├── architecture/
│   ├── requirements.yaml        requirements R1…Rn (required)
│   └── architecture.yaml        blocks, ports, contracts, open issues, measurement plan (required)
├── decisions/NNNN-title.md      decision records, YAML front matter
├── options/options.yaml         alternatives built into the design
├── parts/<MPN>.yaml             part cards
├── dfm/fab-profile.yaml         fab capabilities → generated KiCad rules
├── measurements/YYYY-MM-DD-title.md   bench sessions, YAML front matter
├── reviews/                     <phase>.lock.yaml (written by `hwd approve`), <phase>.authors.yaml
│                                (written by `hwd sign`) and review records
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

### In the schematic

`hwd sheets` draws the architecture as the root sheet of a hierarchical KiCad schematic, so it can be
read next to the design:

- one hierarchical sheet per block, named after the block (or its `sheet`), with its own file
  `cad/<block>.kicad_sch`. Each instance gets its own sheet (`if_channel_I`, `if_channel_Q`), and
  they all share the block's file;
- one `external_ports` sheet for the board's connectors (`board_ports`). Its pins are the nets
  that cross the board's edge, which is also where their protection and filtering go;
- a sheet pin per port, named like the port in capitals: `in` → input, `out` → output,
  `inout` → bidirectional, `power` → passive. Inputs and power go on the left, outputs on the right;
- on each pin, a short wire and a label with the net name. The name comes from the connection's or
  the port's `net`, from the connector pin, or else from whoever drives the net (`CHAN_I_OUT`).
  Labels with the same name are the same net in KiCad, so the root sheet connects the blocks as
  `connections` and the ports' `from`/`to` say. `[x]` pairs instances (I with I, Q with Q).

A new sheet file holds a hierarchical label for each port, and nothing else: the block is drawn
there. Sheets are laid out from left to right following the signal: whoever drives a net sits to
the left of whoever reads it.

After the first run, `hwd sheets` only adds what is missing: a new block, port or connector net.
It never moves or deletes what a person changed in KiCad; a sheet only grows to fit a new pin.
What the architecture no longer has is reported, and is left in place. A reference to a whole block
or connector (`board_ports.usb`, `audio_out[x]`) names no pin, so it is reported and not drawn.
`hwd sheets` refuses while a file it would change is open in KiCad, and `--dry-run` shows what it
would do. Files are written in KiCad 9's format, which KiCad 9 and 10 open.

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
`hwd approve <phase> --by <name>` (with signatures, the reviewer runs `hwd approve <phase>`: see
below), which:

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

### Signatures

Optional. A dossier uses signatures once it has `people.yaml` (`hwd people init`). Then a phase is
closed by its author and its reviewer:

1. The **author** runs `hwd sign <phase>`: this design is mine and ready for review. It signs the
   digest of the phase snapshot and keeps the signature in `reviews/<phase>.authors.yaml`. Several
   authors may sign the same design.
2. The **reviewer** writes the review record and runs `hwd approve <phase>`. If the record does not
   exist yet, `hwd approve` creates it and stops, because the record is what the reviewer signs.
   `hwd approve` refuses unless an author signed exactly this design. It signs the snapshot digest,
   the record's sha256 and the authors it reviewed, and writes the lock with the authors'
   signatures and its own. `--by` is not needed: the key says who you are.

A signature is an SSH signature (`ssh-keygen -Y sign`, namespace `hwd`) made with a key file
protected by a passphrase, asked every time. `hwd` calls ssh-keygen with the private key file and
without ssh-agent, and refuses keys without a passphrase. `hwd key new` creates one
(`~/.ssh/hwd_ed25519`); `hwd key use <file>` uses one you have. The path is kept in
`~/.config/hwd/config.yaml` (or `HWD_SIGNING_KEY`). Nothing else about the person is set up on the
machine: `hwd` finds who you are by looking for your key in `people.yaml` (`hwd whoami`).

```yaml
owners: [mau]
policy:
  self_review: true     # may a reviewer approve a design they signed as author? (default: true)
people:
  - id: mau             # short, unique in the dossier; signatures name it
    name: Mau
    contact: …          # optional
    keys:
      - key: ssh-ed25519 AAAA…
        since: 2026-12-16
        until: 2027-06-30   # a retired key: signatures made while it was valid still verify
signature: …            # an owner's, written by `hwd people`
```

The **owners** decide the policy and who may sign. One of them signs the list: `hwd people init`
(you become its first owner), `hwd people add --id … --name … --key "ssh-ed25519 …"`, or
`hwd people sign` after editing it by hand. The owner's key is the trust anchor, and each machine
pins it, like `known_hosts`: `hwd key trust <fingerprint>`, or `HWD_TRUSTED_KEYS` in CI. Without a
pin, `hwd check` can only warn, since someone could replace the list with their own.

Each signature records the person's id, the key fingerprint, the date, the statement it signs
(project, phase, digest…) and the signature. The date is the one on the signer's machine (there is
no timestamp authority); git history shows when a signature arrived. `hwd check` verifies every signature against
`people.yaml`, within the key's dates, and checks that it is for this phase of this project and
this snapshot. With `people.yaml`, these are errors: a lock without valid author and reviewer
signatures (a lock approved before the dossier used signatures, too: sign and approve it again),
and a review record changed after it was signed. To retire a person, end their keys (`until`)
instead of removing them: a removed key leaves its signatures unverifiable.

Signatures guard against an approval nobody made (an agent or a script writing a lock) and against
editing what was approved. They do not decide who should review: that is the owners' policy.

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
- when the root schematic draws the architecture (`hwd sheets`): its sheets and pins that are not
  blocks or ports (warning), and what the architecture added since (note);
- approved phases against their locks, and against the current approval of the phase above;
- with `people.yaml`: its owner's signature (and that this machine trusts that owner's key), and
  the author and reviewer signatures of every lock and `reviews/<phase>.authors.yaml`.

## 10. Agents

`AGENTS.md` states the rules. For Claude Code, `hwd hook claude` is a PreToolUse hook
(`hwd init --claude` writes it into `.claude/settings.json`). It simulates each Edit/Write/MultiEdit
and denies it if the result changes an approved contract, a generated block or a generated rules
file, or writes a lock, `people.yaml` or `reviews/*.authors.yaml`; it denies `hwd approve`,
`hwd sign`, `hwd people`, `hwd key new|use|trust` and shell writes to those files. It fails open (an
internal error never blocks the agent): `hwd check` in CI is the backstop.
