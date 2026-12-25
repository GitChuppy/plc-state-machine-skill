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

## Rule coverage gaps (GAP analysis)

`Siemens/namingConventions.md` defines **72 rules**; `Siemens/lint.py` currently
enforces **8**: NF005, NF006, NF007, NF008, NF009, NF010, NF012, and NF014
(partially — see below). The PLCopen and Beckhoff linters cover their rule
documents completely (those docs are plain prefix tables with no rule IDs).
This chapter ranks the **64 unimplemented Siemens rules** by how hard they
would be to check — highest difficulty first.

### Tier S — Effectively infeasible with a text linter (NLP / judgment calls)

- **NF001** — English semantics: plurals for arrays, verb-first function names,
  consistent spelling across objects. Needs morphology + a domain dictionary;
  plural detection is ambiguous without word sense. Hardest single rule.
- **NF002** — "meaningful comments": quality judgment, not structure.
- **SE001** — validating transferred actual values requires knowing the valid
  range per variable.
- **PE012** — sorting IF/ELSIF branches "by decreasing likelihood": likeliness
  is unknowable from code.
- **DA010** — identifying *which* blocks are asynchronous (multi-cycle) needs
  behavioral knowledge, not syntax.

### Tier A — Requires whole-program / cross-block analysis (call graphs, dataflow)

- **DA009** — keep used code only: needs a project-wide call graph + symbol
  usage index (unused FBs, dead parameters, commented-out code).
- **SE005** — error codes must be evaluated: interprocedural check whether a
  return value is actually consumed.
- **DA005 / DA006** — data exchange only via formal parameters / statics only
  used internally: cross-block references plus the semantic distinction
  between "call environment" and "interface" blocks.
- **SE002** — temp variables initialized before first use: def-use dataflow
  analysis within the block.
- **DA008** — outputs written once per cycle, never read: intra-block dataflow.
- **PE009** — avoid multiple accesses via the same index: index-variable
  tracking through loops (caching analysis).

### Tier B — Hard but mechanical (heuristics + project metadata)

- **NF011** — one abbreviation per identifier: needs an abbreviation dictionary
  plus camel-case word segmentation (error-prone).
- **NF003** — developer info documentation: block-header template check, but
  templates live in TIA.
- **RU005 / RU006** — symbolic constants / no magic numbers: literal detection
  is easy, "magic number" classification is a false-positive minefield.
- **RU007 / PE017** — hardware-independent programming / multiple I/O-TO
  accesses: need to know which identifiers are I/O or technology objects
  (TIA metadata).
- **AL001** — multi- vs single instances: requires distinguishing declaration
  contexts and knowing which types are FBs.
- **PE006 / PE007** — temp vs static test variables: "only needed this cycle"
  is judgment, though access-frequency heuristics could approximate.
- **PE010** — slice access instead of masking: intent-based pattern
  recognition.

### Tier C — Medium; realistic next implementation targets

Mostly structural/syntactic checks on declarations and statements:

- **DA017** CASE must have ELSE (pure syntax) · **SE007** no `=` on
  Real/LReal comparisons · **PE013 / PE014** blocklists of heavy system
  functions · **DA007** >10 parameters → group into a type (counting)
- **AL002–AL004** array bounds from 0..constant, `ARRAY[*]` parameters,
  string length limits · **PE004 / PE005 / PE008** no Variant params, no
  "mode" param, DInt index variables · **DA016** prefer CASE over ELSIF
  chains · **DA018** avoid jumps/labels · **PE011** simplify IF/ELSE to
  boolean assignment
- **DA011–DA015** enable/execute contracts, status-word conventions
  (`STATUS_`/`ERR_` prefixes, 16# value ranges), diagnostics structure
- **DA019** NVT usage · **DA004** prefer PLC data types over local STRUCTs ·
  **RU004** local variables only (VAR_GLOBAL detection is easy; the "reusable
  object" scoping is the medium part) · **SE003** ENO handling (detect
  `ENO :=` references; full semantics is compiler-level) · **NF013** hide
  optional formal parameters (weak proxy check)

### Tier N/A — Not present in raw ST at all (18 rules)

TIA Portal project settings / library metadata — these would require a
different tool parsing TIA project XML, not an ST text linter:

GL001–GL003, NF004, RU001–RU003, RU008, SE004, SE006, DA001–DA003,
PE001–PE003, PE015, PE016.

### Known partial coverage within implemented rules

- **NF014** — only sub-rules 2 (whitespace around operators) and 4 (line
  break after THEN/ELSE); sub-rules 1, 3, 5, 6 are gaps.
- **NF007** — `unpub` prefix not enforced (invisible in raw ST); quoted
  object names skipped.
- **NF009** — applied to declarations inside VAR sections only, not every
  identifier in the file.
- **NF012** — hex-width checks only; the "use local symbolic constants for
  in-code initialization" half is not enforced.

## Requirements

Python 3.14+ (no third-party dependencies).

## Future tasks

- **CEM tooling as linter playbook/workflow** — investigate adding Cause-and-Effect
  Matrix (CEM) support as a tool inside the linters, e.g. as a playbook or workflow.
  Postponed; no implementation yet. Context: CEM is listed as a programming language
  option in `Siemens/namingConventions.md` (DA002), and there is no established
  Python package for it — PyPI's `cempy` is an empty skeleton, and the notable
  implementations (CERN SISpec / CEM-to-LD, D4-ST/CEM-2-SVA) are research prototypes.
  A custom parser would base itself on the IEC 62881 CEM semantics.