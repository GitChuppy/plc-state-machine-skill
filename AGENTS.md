# AGENTS.md

Skill + documentation repo for building PLC state machines in Structured Text,
plus three standalone naming-convention linters (PLCopen, Beckhoff, Siemens).
It is **not** a packaged Python library — the "code" is three scripts.

## Linters: run & verify

Each vendor folder has a self-contained, read-only linter. Invoke it directly:

```sh
python3 PLCopen/lint.py  <file.st>    # or ./PLCopen/lint.py (executable)
python3 Beckhoff/lint.py <file.st>
python3 Siemens/lint.py  <file.st>
```

Flags: `--list-rules`, `--log FILE`, `--json`, `-q` (plus vendor-specific ones).

- **No test suite and no committed fixtures.** To verify a change, create sample
  ST files (e.g. under `/tmp/opencode/`) with both passing and failing cases and
  diff the output.
- Exit codes: `0` = processing completed (findings are fine); `2` = usage/IO
  error only. Findings must never yield a non-zero exit.
- Linters are **read-only**: they report and continue; they must never rewrite
  the source ST.

## Gotchas

- **The `skills` console script is a dead placeholder.** `pyproject.toml`
  declares `[project.scripts] skills = "skills:main"`, but no `skills` module
  exists and `[tool.uv] package = false` means it is never installed.
  `uv run skills` / `skills` fails — don't use it; call the scripts directly.
- **Each linter is standalone by design; helpers are intentionally duplicated.**
  `mask_text`, `parse_declarations`, `collect_context`, etc. are copied into all
  three files (no shared module). Do not "DRY" them into a common package — that
  breaks the one-executable-per-vendor-folder requirement. Edit each separately.
- **The naming docs contain internal conflicts** (PLCopen control/scope/type
  prefix tables; Siemens NF006 lowerCamelCase vs NF007 `Inst`/`type` prefixes).
  The linters resolve these with a documented precedence — read the precedence
  note in a linter's module docstring before changing a rule, or you may
  reintroduce false positives.
- **Siemens rules are provisional** and will be adjusted later; keep that linter
  modular and easy to edit.

## Skill content gaps (consulting review, 2026-12-28)

Found by role-playing a veteran PLC engineer consulting `SKILL.md` for their next
state machine. None blocks linter work; each is a candidate `SKILL.md` addition.

- **No implementation skeleton.** The diagram shows states/transitions, but the
  skill has no canonical FB/ST skeleton (CASE vs IF chain, where transition guards
  live, output consolidation at egress). Engineers must supply their own pattern.
- **"Called asynchronously" is undefined** (Architectural considerations). In a
  scan-cycle PLC this needs concrete meaning (every-scan at the I/O boundary vs
  call-order execution); readers will guess.
- **No fault-entry patterns.** Error is described (latch + ACK) but not how faults
  are detected: per-state step timeouts, drive error codes, sensor plausibility.
- **TON vs TOF choice unstated** for debouncing ("either"), and no snippet
  distinguishing ungated debouncers (FB head) from state-coupled timers.
- **Filters are formulas only** — no ST code, no first-call init
  (`FILTERED_OUT := RAW_INPUT`), no DT source. OSCAT availability is assumed but
  vendor-dependent (absent in TIA SCL).
- **State-variable init contract unstated**: an enum defaults to its first
  member; "starts in Undefined" is implied by the diagram only.
- **No mode handling** (Auto/Manual/Semi-auto), no alarm-vs-error distinction, and
  no note that an `Emergency` state is not a substitute for fail-safe E-stop.
- **Multi-vendor naming policy unstated**: which house style wins when machines
  span vendors.
- Minor: `--json` / `-q` are documented in README but not SKILL.md; the Siemens
  linter covers only 8/72 documented rules (README GAP analysis), so SKILL.md's
  "check with the linter" over-promises for Siemens.

## Layout

- `PLCopen/`, `Beckhoff/`, `Siemens/` — each holds `namingConventions.md` (rules
  source of truth) + `lint.py`. `Siemens/` also carries reference PDFs **locally
  only** (gitignored via `*.pdf`; a fresh clone will not have them).
- `SKILL.md` — main skill file; links each vendor's doc + linter, and references
  the state machine diagram.
- `stateMachine.drawio` — UML sequence diagram (page 1) + generalized processing
  state machine (page 2); referenced from `SKILL.md`.
- `.debug/` — local scratch area for manual linter verification (e.g.
  `bad_siemens.st`); gitignored, so no fixtures are committed.

## Environment

- Python **3.14** (`.python-version`, `requires-python >= 3.14`). Linters use
  **stdlib only** — nothing to install.
- No CI, formatter, typechecker, or test config in the repo; verification is
  manual.