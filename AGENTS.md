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

## Layout

- `PLCopen/`, `Beckhoff/`, `Siemens/` — each holds `namingConventions.md` (rules
  source of truth) + `lint.py`. `Siemens/` also carries reference PDFs.
- `The PLC-State-Machine.md` — main skill file; links each vendor's doc + linter.
- `dist/` — build/dist artifact dir, gitignored (`dist/.gitignore` = `*`); not
  part of the linter workflow.

## Environment

- Python **3.14** (`.python-version`, `requires-python >= 3.14`). Linters use
  **stdlib only** — nothing to install.
- No CI, formatter, typechecker, or test config in the repo; verification is
  manual.