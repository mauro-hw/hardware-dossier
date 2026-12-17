# AGENTS.md

Rules for AI agents in this project. It is a **Hardware Dossier** (`dossier.yaml`): the design moves
through phases (architecture → schematic → layout) and a person closes each phase.

## Always

- After changing anything in the dossier: `hwd render`, then `hwd check`. A change is not done while
  `hwd check` reports errors.
- Every number you propose in a contract carries `origin: proposed` and its working in `derivation`.
- Every datasheet value goes to `parts/<MPN>.yaml` with page and conditions. If you have not checked it
  against the PDF, `verified: false`.
- To see the architecture in KiCad, `hwd sheets` draws it as the root sheet: a sheet per block, with its
  ports and nets. Draw each block inside its own sheet.
- Decisions with alternatives: `hwd new decision "Title"` (status `proposed`). Bench measurements:
  `hwd new measurement "Title" --id M1`.

## Never

- **Do not run `hwd approve`, `hwd sign`, `hwd people` or `hwd key`**, and do not edit `reviews/*.lock.yaml`,
  `reviews/*.authors.yaml` or `people.yaml`: approving and signing are for people.
- **Do not change the contract of an approved phase** (requirements, ports, contracts, connections; and
  in the schematic: parts, values, MPN, population and connectivity). Write the proposal as a decision
  and ask a person to apply it and re-approve the phase. `hwd check` shows the difference.
- **Do not edit text between `<!-- hwd:begin … -->` and `<!-- hwd:end -->`** or files marked
  `# hwd:generated`: they are regenerated. Change the source data and run `hwd render`.

The Claude Code hook (`hwd hook claude`, in `.claude/settings.json`) blocks those edits, and CI runs
`hwd check` on every push.
