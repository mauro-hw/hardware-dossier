# Hardware Dossier

**My personal approach to hardware design documentation, from boards to chips.**

> **Status: v0.1, early.** This is not a standard (yet). It is my own take on how
> hardware projects could be documented and organised so they are faster to write
> down, easier to review, and readable by both people and AI agents — and `hwd`, a
> command-line project manager that checks, locks and generates that documentation so
> it does not depend on discipline. Feedback, disagreement and war stories are very
> welcome — please open an issue.

## Quick start

```bash
uv tool install git+https://github.com/mauro-hw/hardware-dossier   # or: pipx install …
hwd init my-board --claude --ci github # skeleton + Claude Code guard + CI workflow
cd my-board                            # then create the KiCad project as cad/my-board.kicad_pro
hwd check                              # formats, references, locks, KiCad
hwd render                             # after changing the data: refill the generated blocks and rules
hwd approve architecture --by "Your Name"   # people only: locks the contract
```

| Command | What it does |
|---|---|
| `hwd check [--strict] [--no-kicad] [--format json]` | Verifies the dossier (see [SPEC.md](SPEC.md) §9). Exit 1 on errors. |
| `hwd render [--check]` | Rewrites the generated blocks in Markdown and the `.kicad_dru` from the fab profile. |
| `hwd approve <phase> --by NAME` | Locks a phase's contract, after you confirm it at a terminal. Refuses inside an AI agent. With signatures, the reviewer runs it and signs. |
| `hwd sheets [--dry-run]` | Draws the architecture as the root sheet of the KiCad schematic: a sheet per block, pins and nets. Then only adds what is missing. |
| `hwd sign <phase>` | With signatures: the author signs the phase's design as ready for review. |
| `hwd people init\|add\|sign` · `hwd key new\|use\|show\|trust` · `hwd whoami` | Signatures: who may sign in this dossier, your signing key, and who you are ([SPEC.md](SPEC.md) §6). |
| `hwd diff [phase]` | Semantic diff of each approved phase since its approval. |
| `hwd status` | Phases, open issues and counts. |
| `hwd new decision "Title"` · `hwd new measurement "Title" --id M1` | Records from templates. |
| `hwd init [--lang en\|es] [--claude] [--ci github]` | Skeleton of a new dossier, ready for `hwd check`. Never overwrites a file. |
| `hwd schema <kind>` · `hwd hook claude` | JSON Schemas, Claude Code guard. |

The format is specified in [SPEC.md](SPEC.md); [`examples/usb-ldo`](examples/usb-ldo) is a
small dossier with every file kind. KiCad checks need `kicad-cli` (KiCad 9 or 10). What has been
tested, with which tools and agents, is in [COMPATIBILITY.md](COMPATIBILITY.md).

### The dossier and `hwd`

The **dossier** is the format: plain files in the repository, next to the KiCad project.
**`hwd`** is the tool that keeps it. The relationship is the one between `package.json` and
npm: nobody adopts a format by reading its specification, but because a tool maintains it for
them. A convention without software is homework, and homework is exactly the documentation
burden this project wants to remove.

Today `hwd` mostly *checks*: formats, references, phase locks, generated blocks and design rules.
The next versions are about *writing for you*: part cards from an MPN, an architecture skeleton
from the schematic, decision records drafted from a review.

---

## Why

Software projects have quiet conventions that everyone relies on: a `README`, a
`LICENSE`, a changelog, tests, CI. Because of them, any developer (and now any AI
agent) can open an unfamiliar repository and find their way around in minutes.

Hardware projects rarely have that. The schematic and the layout are versioned
somewhere, but the knowledge that makes them understandable lives in people's
heads, meeting notes, email threads and a folder of PDFs. I want to attack three
problems in particular:

1. **Documentation is slow.** It is usually written after the fact, if at all, and
   it drifts away from the design as soon as the next revision starts.
2. **Decisions are forgotten.** Why is this capacitor here? Why this regulator and
   not the other one? Why is there an unpopulated 0 Ω on the 3V3 rail? Six months
   later nobody remembers, and someone "cleans it up".
3. **Manufacturer information is scattered and transcribed by hand.**
   - PCB fabs publish their capabilities as web pages and PDFs, and every designer
     translates them into design rules manually.
   - Datasheets are downloaded ad hoc. Nobody knows which revision a value was
     taken from, on which page, under which conditions — or whether an erratum
     has been published since.

The idea of **Hardware Dossier** is simple: a hardware design repository should
have a predictable structure, like a software repository does, and that structure
should capture the *why* of the design, not only the *what*.

## The dossier

This is the layout of v0.1 (details in [SPEC.md](SPEC.md)). Nothing here is final.

```
my-board/
├── dossier.yaml          the project map: board, language, CAD project, path overrides
├── README.md             what it is, status, how to build and fabricate it
├── AGENTS.md             what an AI agent may and may not touch, per phase
├── architecture/
│   ├── requirements.yaml what the board must do (R1…Rn)
│   └── architecture.yaml blocks, ports and contracts (voltages, currents, interfaces)
├── decisions/            decision records (ADRs for hardware), with evidence
│   └── 0001-ldo-vs-buck.md
├── options/              things placed "just in case": spare gates, 0 Ω links,
│   └── options.yaml      jumpers, DNP and dual footprints — and why
├── parts/                manufacturer data for the parts that matter:
│   └── TPS7A02.yaml      datasheet source + revision, values used + page, errata
├── dfm/
│   └── fab-profile.yaml  the manufacturer's capabilities, as data → KiCad rules (generated)
├── measurements/         bench sessions that close contracts
├── reviews/              review records and phase locks, one per phase
├── releases/             one per fabrication run: what was built, and what changed
├── cad/                  the EDA project itself (KiCad first): cad/my-board.kicad_pro…
└── docs/                 free narrative; any Markdown can hold blocks generated from the data
```

### What each part is for

- **`architecture/`** — The design split into blocks (power, MCU, RF…). Each block
  declares a *contract*: its ports and what it guarantees (e.g. "3.3 V, up to
  300 mA"). The schematic can change freely as long as it honours the contract.
- **`decisions/`** — One short record per meaningful decision: context, options
  considered, what was chosen, consequences, and the evidence behind it (datasheet
  page, simulation, measurement). Discarded alternatives live here.
- **`options/`** — Not discarded alternatives, but alternatives *built into* the
  design: spare logic gates for a metal-only fix, 0 Ω links, jumpers, unpopulated
  or dual footprints. Each entry says which parts are involved, the default
  population, what the alternative enables, why it exists and how to switch.
  Writing them down protects them from well-meant clean-ups and tells you, release
  after release, which ones were ever used.
- **`parts/`** — For each part that matters, where its data comes from: datasheet
  URL, document revision, retrieval date and a hash of the exact file, plus the
  values the design relies on *with page and conditions*, known errata and
  lifecycle status. The PDF itself does not need to be committed (licensing); the
  reference and hash are enough to know exactly what was read.
- **`dfm/`** — The fab's capabilities stored as data, from which the EDA design
  rules are generated. Changing fab, or moving to a more expensive process tier,
  becomes a visible, reviewable change instead of a silent edit in a dialog box.
- **`measurements/`** — Bench sessions, each one tied to the contracts it closes.
  A contract without a way to verify it is only a wish.
- **`reviews/`** — A record for each phase review (architecture, schematic,
  layout): who reviewed, what was found, what was accepted; and the lock that
  `hwd approve` writes, so `hwd check` can tell what changed since. Optionally signed:
  the author signs the design with an SSH key, and the reviewer signs the review.
- **`releases/`** — In hardware, the version that matters is the one that gets
  fabricated. Each release records what was built, with which rules and options,
  and why it differs from the previous one.
- **`AGENTS.md`** — The rules of the game for AI agents working on the project.

## Principles

1. **Phases with contracts.** Architecture → schematic → layout. Each phase is
   closed by a human review. A lower phase can change anything that does not break
   the contract of the phase above; breaking it means proposing a change upstream.
   And when the phase above is approved again with a different contract, the phases
   below go back to review: an approval only stands on the contract it was made against.
2. **Lock the contract, not the drawing.** Moving symbols around to make a
   schematic readable is free. Changing parts, values or connections in a reviewed
   block is a proposal.
3. **Decisions are first-class.** If it is worth arguing about in a meeting, it is
   worth a short record — with evidence, not just opinions.
4. **Options are intentional.** Anything placed "just in case" is documented, so
   nobody removes it by accident and nobody keeps paying for it forever.
5. **Manufacturer data is data.** Fab capabilities and datasheet values should be
   machine-readable and traceable to their source, not copied by hand.
6. **The fabricated revision is the real version.** Commits are working history;
   releases are what reached the factory.
7. **Agents propose, humans decide.** An AI agent can draft, check and suggest. It
   should not be able to modify a reviewed phase or approve its own changes.
8. **Tool-neutral convention, tool-specific adapters.** The dossier is plain text.
   Only the parts that read the design or generate rules depend on the EDA tool.
   I start with KiCad because it is open and its files are text.

## What this is not

- Not a replacement for an EDA tool, for git, or for a PLM system.
- Not a web application. It is a file format and a command-line tool, `hwd`, that
  runs on your machine, in CI and as a guard for AI agents.
- Not a standard. Maybe one day, if enough people find it useful.

## Prior art and neighbours

I do not want to reinvent what already exists. Some related work:

- **Open hardware publishing standards** such as DIN SPEC 3105 and the Open
  Know-How Manifest focus on licensing, documentation and making open projects
  findable and reproducible. Hardware Dossier focuses on the *engineering process*
  and applies equally to closed, commercial projects.
- **[CircuitData](https://circuitdata.github.io/CircuitData-Language)** — an open
  language (v1.0, 2018) that already defines a *capabilities* section for PCB
  manufacturers. A natural input for `dfm/`.
- **IPC-2581** — open design-to-manufacturing data exchange, including a
  bidirectional stackup exchange.
- **[KiRI](https://github.com/leoheck/kiri)** and **[KiBot](https://kibot.readthedocs.io)**
  — visual diffs and automated outputs/checks for KiCad projects.
- **[atopile](https://github.com/atopile/atopile)** — electronics as code, with
  modules, interfaces, units, tolerances and assertions. Very close to the idea of
  contracts, for people who want to write their design as code.
- **Commercial suites** such as Zuken CR-8000 System Planner, Altium 365 and
  AllSpice cover parts of this (architecture planning, requirements, git-based
  reviews), each inside its own ecosystem.

## Roadmap

- **v0.1** (this) — `SPEC.md` and JSON Schemas; `hwd check`, phase locks with
  semantic diffs for the architecture and the schematic ("R1 value: 0 → 10"), phases
  sent back to review when the one above changes, generated Markdown blocks, design
  rules generated from the fab profile (and verified to load in KiCad), a KiCad
  adapter, a Claude Code guard, and an example dossier (USB 5 V → 3.3 V LDO).
- **v0.2** — Tools that write for you: datasheet tooling (`hwd part add/refresh`:
  download, hash, detect a new revision or lifecycle change) and an architecture
  skeleton generated from the schematic's sheets and hierarchical pins. Also releases,
  layout locks, a CircuitData importer for fab profiles, a guard for shell commands run
  by agents (today only file edits are checked before they happen), a clear message for
  KiCad versions older than 9, a KiCad project in the example, and experiments with
  other EDA tools.

## Open questions

These are the questions I would like the industry — EDA vendors, fabs, component
manufacturers and fellow engineers — to think about:

1. **Fab capabilities.** An open format for them has existed since 2018. Why do fabs
   still publish capabilities only as web pages and PDFs?
2. **Datasheets as data.** IBIS made I/O behaviour machine-readable decades ago.
   Why are the key parameters of a datasheet (absolute maximums, recommended
   conditions, package data) still locked inside PDFs?
3. **Errata and lifecycle.** How do I find out, automatically, that a part I used
   two revisions ago has a new erratum or went NRND?
4. **Neutral design data.** Can EDA tools export schematic hierarchy and
   connectivity in a neutral format, so checks like these work across tools?
   (IPC-2581 describes the board, but the schematic hierarchy is lost.)
5. **Decision memory.** What is the smallest decision record that is worth
   writing *during* design, not after it?
6. **Agents.** How should an AI agent's permissions be scoped in a hardware
   project? What should it never be allowed to do?
7. **Chips and boards.** Do spare cells and metal-only ECOs in silicon map cleanly
   onto 0 Ω links and DNP footprints on a board? Where does the analogy break?

## Feedback

This is a personal project and an open invitation to discuss. If you design
hardware — boards, chips, or both — and something here resonates or sounds wrong,
please open an issue.

## License

[MIT](LICENSE)
