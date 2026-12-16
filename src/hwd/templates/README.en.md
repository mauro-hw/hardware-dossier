# $title

<!-- What this board is and what it is for, in one or two sentences. -->

## Status

<!-- hwd:begin phases -->
<!-- hwd:end -->

## Requirements

<!-- hwd:begin requirements -->
<!-- hwd:end -->

## Where things are

This repository is a [Hardware Dossier](https://github.com/mauro-hw/hardware-dossier), checked with `hwd`:

- `architecture/`: requirements, blocks, ports and contracts.
- `decisions/`: decision records. `options/`: alternatives built into the design.
- `parts/`: part cards (datasheet source and the values the design relies on).
- `dfm/`: the fab's capabilities, from which the KiCad design rules are generated.
- `measurements/`: bench sessions. `reviews/`: review records and phase locks.
- `cad/`: the KiCad project. `docs/`: free narrative.
- `AGENTS.md`: what an AI agent may and may not do here.

After changing anything: `hwd render`, then `hwd check`.
