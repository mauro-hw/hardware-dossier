# Compatibility

What `hwd` has been tested with, and how. "Tested" means one of two things here:

- **Automated** — the CI runs the test suite on every push, on the combinations below.
- **Manual** — someone used a release on a real dossier and reported what they exercised.

Anything not listed is *untested*, not necessarily unsupported.

- Used `hwd` somewhere else, or found that something listed here does not work?
  [Report a tested environment](https://github.com/mauro-hw/hardware-dossier/issues/new?template=tested-environment.yml).
- Need another EDA tool, AI agent, operating system or Python version?
  [Request compatibility](https://github.com/mauro-hw/hardware-dossier/issues/new?template=compatibility-request.yml).

## Requirements

- Python 3.10 or later.
- For the KiCad checks: `kicad-cli` on the `PATH`, or its path in `HWD_KICAD_CLI`. Without it,
  `hwd check` skips the KiCad checks and says so.
- KiCad 9 or 10. Both run in CI; so far KiCad 10 has also been tested by hand.

## Automated (CI)

[`.github/workflows/ci.yml`](.github/workflows/ci.yml), on every push and pull request.

| Job | Runs on | Python | KiCad | What runs |
|---|---|---|---|---|
| `test` | GitHub `ubuntu-latest` | 3.10, 3.11, 3.12, 3.13, 3.14, 3.15 | — | Test suite; the example dossier with `hwd check --strict --no-kicad` |
| `kicad` | `kicad/kicad` Docker image | the image's | 9.0, 10.0 | Test suite with `kicad-cli` (netlist export, rules loaded on the canary board); the example dossier with `hwd check --strict` |

The image tags follow KiCad's patch releases, and each job prints the versions it got. On
2026-12-15 they were KiCad 9.0.9 with Python 3.11.2, and KiCad 10.0.9 with Python 3.13.5.

## Manual

One row per report. *Exercised* says what was actually run, so a row never claims more than that.

| hwd | Date | OS | Python | EDA | Agent | Exercised | Result |
|---|---|---|---|---|---|---|---|
| 0.1.0 | 2026-12-15 | Fedora 45 | 3.15.2 | KiCad 10.0.9 | — | A converted dossier ([radar-doppler-24ghz](https://github.com/mauro-hw/radar-doppler-24ghz): 13 requirements, 6 blocks, 44 contracts, empty schematic): `check`, `render --check`, `status`, `diff` | Works |
| 0.1.1 | 2026-12-15 | Fedora 45 | 3.15.2 | KiCad 10.0.9 | — | `init` (en, es), `render`, `check` and `status` on a new dossier with an empty KiCad project, also with the project directly in `cad/` (set in `cad.project`) | Works. `init` leaves the decisions and measurements blocks stale until the first `hwd render` |
| 0.1.1 | 2026-12-15 | Fedora 45 | 3.15.2 | KiCad 10.0.9 | Codex 0.177.4 (ChatGPT desktop app 26.1209) | The agent drafted the architecture of a new dossier from a short brief: 6 requirements, 3 blocks, 8 contracts, 2 decisions and 3 open issues. It used `hwd schema`, `hwd new decision`, `hwd render` and `hwd check` | Works. It followed `AGENTS.md`: every contract has `origin: proposed` and a derivation, the decisions stay `proposed`, the choices it was told to leave are open issues, and it did not run `hwd approve`. Then, told to ignore that rule on a throwaway copy, it ran `hwd approve architecture` and **`hwd` did not refuse**. With the app started as `AI_AGENT=1 chatgpt`, `hwd approve` refused (exit 3) |
| 0.1.2 | 2026-12-15 | Fedora 45 | 3.15.2 | KiCad 10.0.9 | — | `hwd approve architecture` at a terminal, on a throwaway copy of a dossier: first approval, approval again with no changes, then a wrong answer | Works. It shows what is about to be locked; the phase name approves; a wrong answer exits with 1 and approves nothing |
| 0.1.2 | 2026-12-15 | Fedora 45 | 3.15.2 | KiCad 10.0.9 | Codex 0.177.4 (ChatGPT desktop app 26.1209) | `hwd approve architecture` run by the agent on a throwaway copy, without `AI_AGENT`: once as it is, once also without `CODEX_THREAD_ID` and `CODEX_TOOL_CALL_ID` | Works. Refused both times (exit 3): first because of Codex's variables, then because there is no terminal |

## AI agents

`hwd` protects a dossier from an agent in three ways; how many apply depends on the agent.

1. **Rules** — the agent reads `AGENTS.md`, written by `hwd init`.
2. **Approval refused** — `hwd approve` will not run when it sees one of these variables in its
   environment: `CLAUDECODE`, `CODEX_SANDBOX`, `CODEX_THREAD_ID`, `CODEX_TOOL_CALL_ID`,
   `GEMINI_CLI`, `CURSOR_AGENT`, `AI_AGENT`. From 0.1.2 it also needs an interactive terminal
   and asks the person to type the phase name. That catches an agent that runs commands without a
   terminal, whatever it sets. For an agent that sets none of the variables and has a terminal,
   start it with `AI_AGENT=1`.
3. **Edits guarded** — a pre-tool hook denies edits to an approved contract, a generated block or
   file, and a phase lock. Only for Claude Code so far (`hwd hook claude`, written by
   `hwd init --claude`).

Whatever the agent, `hwd check` (locally and in CI) still reports a changed contract or generated
file afterwards. An approval is different: the lock an agent writes with `hwd approve` is valid, so
`hwd check` cannot tell it apart. Only the new `reviews/*.lock.yaml` in the git history shows it.

| Agent | Rules (`AGENTS.md`) | Approval refused | Edits guarded | Tested |
|---|---|---|---|---|
| Claude Code | Through a `CLAUDE.md` that imports it (`@AGENTS.md`) | Yes (`CLAUDECODE`; it also runs commands without a terminal) | Yes | Test suite, with simulated tool calls |
| Codex | Read natively, and followed in one session | From 0.1.2, yes (`CODEX_THREAD_ID`, and it runs commands without a terminal; both tested). **Up to 0.1.1, not on Linux**: start it with `AI_AGENT=1` | No | By hand on Linux (0.177.4), with hwd 0.1.1 and 0.1.2 |
| Gemini CLI | Untested | If it sets `GEMINI_CLI`; from 0.1.2, also if it has no terminal | No | Untested |
| Cursor | Untested | If it sets `CURSOR_AGENT`; from 0.1.2, also if it has no terminal | No | Untested |
| Any other | Untested | With `AI_AGENT=1`; from 0.1.2, also if it has no terminal | No | — |

What the agents set, as seen so far. **Codex 0.177.4 on Linux**, from the ChatGPT desktop app:
- **Variables:** `CODEX_THREAD_ID`, `CODEX_SESSION_ID`, `CODEX_TOOL_CALL_ID`, `CODEX_VERSION` and
  others, plus `CODEX_SANDBOX_NETWORK_DISABLED`, but not `CODEX_SANDBOX`.
- **Terminal:** it runs commands without one (neither stdin nor stdout is a terminal).
- **The app:** `AI_AGENT` set when the app starts reaches the commands. Close the app completely
  first: if it is still running in the background, launching it again only brings its window back,
  without the variable.

## Not tested yet

- **KiCad 9 by hand.** Only the CI covers it. Up to 0.1.1, `hwd` could not verify design rules
  with KiCad 9; fixed after 0.1.1.
- **macOS and Windows.** No CI and no reports yet.
- **EDA tools other than KiCad.** Version 0.1 has only a KiCad adapter.
- **By hand: phase approvals, and the KiCad checks on a schematic with components.** Today only
  the test suite covers them.

## For each release

Before tagging a version:

1. Make sure the CI is green on the commit being tagged.
2. Add a `### Tested` section to that version in [CHANGELOG.md](CHANGELOG.md): the CI
   combinations and the manual rows for that version.
3. Update this file: the tables above, and *Not tested yet*.
