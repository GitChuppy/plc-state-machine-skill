# SKILLS — PLC State Machine Skill

Authoritative guidance for building PLC state machines in Structured Text (ST),
plus per-vendor naming-convention linters.

## Start here

Read [`The PLC-State-Machine.md`](./The%20PLC-State-Machine.md) — the main skill
file. Its **Naming conventions** section links each vendor's rules document and,
directly below it, the matching read-only linter.

## Linters

Each linter is a standalone Python 3 script (stdlib only). It reads raw ST,
reports naming/formatting violations to stdout, and **never modifies the
source**. Processing continues after unexpected results; exit code is `0` when
processing completed (even with findings) and `2` only on file/usage errors.

| Vendor  | Rules doc                              | Linter                          |
| ------- | -------------------------------------- | ------------------------------- |
| PLCopen | `PLCopen/namingConventions.md`         | `PLCopen/lint.py`               |
| Beckhoff| `Beckhoff/namingConventions.md`        | `Beckhoff/lint.py`              |
| Siemens | `Siemens/namingConventions.md` (provisional) | `Siemens/lint.py`        |

Usage:

```sh
python3 PLCopen/lint.py  <file.st>   # add --list-rules to see the rule table
python3 Beckhoff/lint.py <file.st>
python3 Siemens/lint.py  <file.st>
```

Common flags: `--log FILE` (also write the report), `--json`, `-q` (summary
only), `--list-rules`.

## Requirements

Python 3.14+ (no third-party dependencies).