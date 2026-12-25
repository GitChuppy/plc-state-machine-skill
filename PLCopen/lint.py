#!/usr/bin/env python3
"""PLCopen ST naming-convention linter (read-only).

Reads raw Structured Text (ST) files and reports violations of the naming
conventions documented in ./namingConventions.md. Files are never modified;
findings are printed to stdout and optionally written to a log file (--log).
Processing continues after unexpected results (a parse problem is reported
as a finding, not a crash).

Rules
-----
PLC001 error    constants (VAR CONSTANT sections) must be UPPER_SNAKE_CASE
PLC002 error    variables must start with the prefix of their declared type
                (type table); skipped for formal parameters and scoped
                sections governed by a more specific table
PLC003 error    declarations must carry their construct prefix:
                FUNCTION_BLOCK -> fb, PROGRAM -> prg, TYPE..ENUM -> e,
                TYPE..STRUCT -> st
PLC004 error    formal parameters: VAR_INPUT -> 'i', VAR_OUTPUT -> 'o'
                (control table); disable with --no-control-prefix
PLC005 error    scoped variables: VAR_TEMP -> 'tmp', VAR_GLOBAL -> 'g'
                (scope table); disable with --no-scope-prefix

Prefix precedence (documented interpretation of the three tables):
    control (formal parameters) > scope (temp/global) > type (everything else).
The scope table's "local scope -> l" and "POU parameter -> p" prefixes are NOT
enforced because they collide with the control/type tables.

Note: namingConventions.md also asks for UPPER_SNAKE_CASE on user-defined
types; that conflicts with the lowercase prefix table (ENUM -> e), so only
the prefix table is enforced for type names.

Output format
-------------
Each violation is printed as the offending source line, a caret underline at
the error position, a separator, and a machine-readable header:

    This is a ST line with a single <error>.
                                  ^^^^^^^
    ----------------------------------------------
    Violation of Rule PLC004 @ line 11, col 5:
    input 'enable' must start with prefix 'i'
    Internal type reflected as BOOL
    ______________________________________________

The 'Internal type reflected as ...' context line is shown for findings on
declarations whose declared type is known; it is omitted when no type applies.
Parse problems are reported as one-line entries.

Usage
-----
    python3 PLCopen/lint.py FILE [FILE...] [--log LOG] [--json] [-q]
        [--no-control-prefix] [--no-scope-prefix] [--list-rules]

Exit codes: 0 = processed (findings may exist), 2 = usage/IO error.
"""

import argparse
import json
import re
import sys
from dataclasses import dataclass, asdict, field
from pathlib import Path

VERSION = "0.2.0"

RULES = {
    "PLC001": ("error", "constants must be UPPER_SNAKE_CASE"),
    "PLC002": ("error", "variables must start with their type prefix"),
    "PLC003": ("error", "declarations must carry their construct prefix"),
    "PLC004": ("error", "formal parameters must use control prefix i/o"),
    "PLC005": ("error", "scoped variables must use scope prefix tmp/g"),
}

# Type -> name prefix (type table in namingConventions.md)
TYPE_PREFIX = {
    "ENUM": "e", "ARRAY": "a", "STRUCT": "st", "REFERENCE": "ref",
    "FUNCTION_BLOCK": "fb", "PROGRAM": "prg",
    "BOOL": "x", "SINT": "si", "INT": "i", "DINT": "di", "LINT": "li",
    "USINT": "usi", "UINT": "ui", "UDINT": "udi", "ULINT": "uli",
    "REAL": "r", "LREAL": "lr", "TIME": "tim", "LTIME": "ltim",
    "DATE": "dt", "LDATE": "ldt", "TIME_OF_DAY": "tod",
    "LTIME_OF_DAY": "ltod", "DATE_AND_TIME": "dt", "LDATE_AND_TIME": "ldt",
    "STRING": "str", "WSTRING": "str", "CHAR": "c", "WCHAR": "wc",
    "BYTE": "by", "WORD": "w", "DWORD": "d", "LWORD": "lw",
}

CONTROL_PREFIX = {"VAR_INPUT": "i", "VAR_OUTPUT": "o"}   # control table
SCOPE_PREFIX = {"VAR_TEMP": "tmp", "VAR_GLOBAL": "g"}    # scope table

KEYWORDS = {
    "program", "end_program", "function", "end_function", "function_block",
    "end_function_block", "type", "end_type", "struct", "end_struct",
    "array", "of", "at", "retain", "constant", "read_only", "var", "end_var",
    "var_input", "var_output", "var_in_out", "var_temp", "var_stat",
    "var_constant", "var_global", "var_external", "var_access", "var_config",
    "if", "elsif", "else", "then", "case", "end_case", "for", "to", "by",
    "do", "end_for", "while", "end_while", "repeat", "until", "exit",
    "return", "and", "or", "xor", "not", "mod", "rem", "true", "false",
    "null", "reference", "pointer", "bool", "sint", "int", "dint", "lint",
    "usint", "uint", "udint", "uli", "real", "lreal", "time", "ltime",
    "date", "ldate", "tod", "ltod", "dt", "ldt", "string", "wstring",
    "char", "wchar", "byte", "word", "dword", "lword", "end_if", "endcase",
    "region", "end_region", "action", "end_action", "step", "transition",
    "initial_step", "pragma", "with", "goto", "label",
}


# ---------------------------------------------------------------------------
# Mask comments / strings / attribute braces with spaces (positions intact)
# ---------------------------------------------------------------------------
def mask_text(text: str) -> str:
    out = list(text)
    n = len(text)
    i, state = 0, "code"
    while i < n:
        ch = text[i]
        nxt = text[i + 1] if i + 1 < n else ""
        if state == "code":
            if ch == "'":
                state, out[i] = "str", " "
            elif ch == "(" and nxt == "*":
                state, out[i], out[i + 1] = "blk", " ", " "
                i += 1
            elif ch == "{":
                state, out[i] = "brk", " "
            elif ch == "/" and nxt == "/":
                state, out[i], out[i + 1] = "ln", " ", " "
                i += 1
        elif state == "str":
            if ch == "'":
                if nxt == "'":
                    out[i] = out[i + 1] = " "
                    i += 1
                    continue
                state, out[i] = "code", " "
            else:
                out[i] = " "
        elif state == "blk":
            if ch == "*" and nxt == ")":
                state, out[i], out[i + 1] = "code", " ", " "
                i += 1
                continue
            out[i] = " "
        elif state == "brk":
            if ch == "}":
                state, out[i] = "code", " "
            else:
                out[i] = " "
        elif state == "ln":
            if ch != "\n":
                out[i] = " "
            else:
                state = "code"
        i += 1
    return "".join(out)


def line_of(text: str, pos: int) -> int:
    return text.count("\n", 0, pos) + 1


# ---------------------------------------------------------------------------
# Extraction
# ---------------------------------------------------------------------------
VAR_RE = re.compile(r"\b(VAR(?:_[A-Za-z]+)?)\b", re.IGNORECASE)
END_VAR_RE = re.compile(r"\bEND_VAR\b", re.IGNORECASE)


def extract_var_sections(masked: str):
    """Return (kind, content_start, content) for every VAR...END_VAR block."""
    sections, search_from = [], 0
    while True:
        m = VAR_RE.search(masked, search_from)
        if not m:
            break
        kind = m.group(1).upper()
        eol = masked.find("\n", m.end())
        if eol == -1:
            eol = len(masked)
        if "CONSTANT" in masked[m.end():eol].upper():
            kind = "VAR_CONSTANT"
        end_m = END_VAR_RE.search(masked, m.end())
        if end_m:
            content = masked[m.end():end_m.start()]
            search_from = end_m.end()
        else:
            content = masked[m.end():]
            search_from = len(masked)
        sections.append((kind, m.end(), content))
    return sections


DECL_RE = re.compile(
    r"^(?P<name>[A-Za-z_][A-Za-z0-9_]*)\s*(?:AT\s+[^:]+?)?\s*:\s*(?P<rest>.+)$",
    re.DOTALL,
)


def parse_declarations(content: str):
    """Parse 'name : TYPE [:= init];' chunks; yields (name, type, init, pos)."""
    offset = 0
    for chunk in content.split(";"):
        start = offset
        offset += len(chunk) + 1  # include the ';' separator
        m = DECL_RE.match(chunk.strip())
        if not m:
            continue
        rest = m.group("rest")
        assign = re.search(r":=", rest)
        type_str, init = (rest[: assign.start()], rest[assign.end():]) \
            if assign else (rest, "")
        name = m.group("name")
        pos = start + chunk.find(name)
        yield name, type_str.strip(), init.strip(), pos


def parse_type(type_str: str):
    """Return (kind, arg) for a declared type expression."""
    t = type_str.strip()
    m = re.match(r"ARRAY\s*\[[^\]]*\]\s+OF\s+(.+)$", t, re.IGNORECASE | re.DOTALL)
    if m:
        return "ARRAY", m.group(1).strip()
    if re.match(r"^STRUCT\b", t, re.IGNORECASE):
        return "STRUCT", None
    m = re.match(r"(?:REFERENCE|REF)\s+TO\s+(.+)$", t, re.IGNORECASE | re.DOTALL)
    if m:
        return "REFERENCE", m.group(1).strip()
    m = re.match(r"^([A-Za-z_][A-Za-z0-9_]*)$", t)
    if m:
        return "NAME", m.group(1)
    return "UNKNOWN", t


def collect_context(masked: str):
    """Map declared TYPE / block names to their kind."""
    type_kinds, block_kinds = {}, {}
    for m in re.finditer(r"\bTYPE\s+([A-Za-z_][A-Za-z0-9_]*)\s*:", masked):
        name = m.group(1)
        end_m = re.compile(r"\bEND_TYPE\b", re.IGNORECASE).search(masked, m.end())
        body = masked[m.end(): end_m.start()] if end_m else ""
        if re.match(r"\s*STRUCT\b", body, re.IGNORECASE):
            type_kinds[name] = "STRUCT"
        elif re.match(r"\s*\(", body):
            type_kinds[name] = "ENUM"
        else:
            type_kinds[name] = "ALIAS"
    for pattern, kind in (
        (r"\bFUNCTION_BLOCK\s+(?:\"([^\"]+)\"|([A-Za-z_][A-Za-z0-9_]*))",
         "FUNCTION_BLOCK"),
        (r"\bPROGRAM\s+(?:\"([^\"]+)\"|([A-Za-z_][A-Za-z0-9_]*))", "PROGRAM"),
        (r"\bCLASS\s+(?:\"([^\"]+)\"|([A-Za-z_][A-Za-z0-9_]*))", "FUNCTION_BLOCK"),
    ):
        for m in re.finditer(pattern, masked, re.IGNORECASE):
            block_kinds[m.group(1) or m.group(2)] = kind
    return type_kinds, block_kinds


# ---------------------------------------------------------------------------
# Findings + linting
# ---------------------------------------------------------------------------
SEPARATOR = "-" * 46
SEPARATOR_END = "_" * 46


@dataclass
class Finding:
    file: str
    line: int
    col: int
    length: int
    rule: str
    severity: str
    message: str
    source: str = ""
    context: list = field(default_factory=list)

    def to_text(self) -> str:
        """Standardized, AI-readable violation block."""
        if self.rule == "PARSE":
            return f"{self.file}: [PARSE] {self.message}"
        caret = " " * (self.col - 1) + "^" * max(1, self.length)
        lines = [
            self.source,
            caret,
            SEPARATOR,
            f"Violation of Rule {self.rule} @ line {self.line}, "
            f"col {self.col}:",
            self.message,
            *self.context,
            SEPARATOR_END,
        ]
        return "\n".join(lines)


def expected_type_prefix(type_name, type_kinds, block_kinds):
    """Type-table prefix for a declared type, or None if unresolvable."""
    t = type_name.upper()
    if t in TYPE_PREFIX:
        return TYPE_PREFIX[t]
    if t in type_kinds:
        kind = type_kinds[t]
        if kind == "ENUM":
            return TYPE_PREFIX["ENUM"]
        if kind == "STRUCT":
            return TYPE_PREFIX["STRUCT"]
        return None  # alias: cannot resolve reliably
    if t in block_kinds:
        return TYPE_PREFIX.get(block_kinds[t])
    return None


def lint_file(path: Path, opts) -> list:
    text = path.read_text(encoding="utf-8", errors="replace")
    masked = mask_text(text)
    src_lines = text.splitlines()
    type_kinds, block_kinds = collect_context(masked)
    findings = []

    def add(pos: int, length: int, rule: str, message: str, type=None):
        line = line_of(masked, pos)
        col = pos - masked.rfind("\n", 0, pos)  # rfind == -1 -> col = pos+1
        source = src_lines[line - 1] if 1 <= line <= len(src_lines) else ""
        context = [f"Internal type reflected as {type}"] if type else []
        findings.append(Finding(str(path), line, col, length, rule,
                                RULES[rule][0], message, source, context))

    for kind, start, content in extract_var_sections(masked):
        for name, type_str, _init, pos in parse_declarations(content):
            pos += start
            ptype, targ = parse_type(type_str)

            if kind == "VAR_CONSTANT":
                # PLC001 constants
                if not re.match(r"^[A-Z][A-Z0-9]*(_[A-Z0-9]+)*$", name):
                    add(pos, len(name), "PLC001",
                        f"constant '{name}' must be UPPER_SNAKE_CASE",
                        type=type_str)
                continue

            # PLC004 control prefixes (formal parameters)
            if kind in CONTROL_PREFIX and not opts.no_control_prefix:
                cp = CONTROL_PREFIX[kind]
                if not name.lower().startswith(cp):
                    add(pos, len(name), "PLC004",
                        f"{'input' if kind == 'VAR_INPUT' else 'output'} "
                        f"'{name}' must start with prefix '{cp}'",
                        type=type_str)
                continue  # control table governs formal parameters

            # PLC005 scope prefixes (temp/global)
            if kind in SCOPE_PREFIX and not opts.no_scope_prefix:
                sp = SCOPE_PREFIX[kind]
                if not name.lower().startswith(sp):
                    add(pos, len(name), "PLC005",
                        f"{kind} variable '{name}' must start with "
                        f"prefix '{sp}'", type=type_str)
                continue  # scope table governs these sections

            # PLC002 type prefixes (everything else)
            if ptype == "ARRAY":
                exp = TYPE_PREFIX["ARRAY"]
            elif ptype == "STRUCT":
                exp = TYPE_PREFIX["STRUCT"]
            elif ptype == "REFERENCE":
                exp = TYPE_PREFIX["REFERENCE"]
            else:
                exp = expected_type_prefix(targ, type_kinds, block_kinds)
            if exp and not name.lower().startswith(exp):
                add(pos, len(name), "PLC002",
                    f"variable '{name}' of type '{type_str}' must start "
                    f"with prefix '{exp}'", type=type_str)

    # PLC003 construct prefixes
    for m in re.finditer(
            r"\b(FUNCTION_BLOCK|PROGRAM)\s+(?:\"([^\"]+)\"|([A-Za-z_][A-Za-z0-9_]*))",
            masked, re.IGNORECASE):
        name = m.group(2) or m.group(3)
        npos = m.start(2) if m.group(2) else m.start(3)
        exp = TYPE_PREFIX[m.group(1).upper()]
        if not name.lower().startswith(exp):
            add(npos, len(name), "PLC003",
                f"{m.group(1)} '{name}' must start with prefix '{exp}'")
    for m in re.finditer(r"\bTYPE\s+([A-Za-z_][A-Za-z0-9_]*)\s*:", masked):
        name = m.group(1)
        end_m = re.compile(r"\bEND_TYPE\b", re.IGNORECASE).search(masked, m.end())
        body = masked[m.end(): end_m.start()] if end_m else ""
        if re.match(r"\s*\(", body):
            exp = TYPE_PREFIX["ENUM"]
        elif re.match(r"\s*STRUCT\b", body, re.IGNORECASE):
            exp = TYPE_PREFIX["STRUCT"]
        else:
            continue
        if not name.lower().startswith(exp):
            add(m.start(1), len(name), "PLC003",
                f"type '{name}' must start with prefix '{exp}'")

    return findings


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Read-only linter for PLCopen ST naming conventions.")
    ap.add_argument("files", nargs="*", help="raw ST source file(s)")
    ap.add_argument("--log", metavar="FILE", help="also write report to FILE")
    ap.add_argument("--json", action="store_true", help="JSON output")
    ap.add_argument("-q", "--quiet", action="store_true",
                    help="only print summary and parse errors")
    ap.add_argument("--no-control-prefix", action="store_true",
                    help="disable PLC004 (i/o control prefixes)")
    ap.add_argument("--no-scope-prefix", action="store_true",
                    help="disable PLC005 (tmp/g scope prefixes)")
    ap.add_argument("--list-rules", action="store_true")
    ap.add_argument("--version", action="version", version=VERSION)
    args = ap.parse_args(argv)

    if args.list_rules:
        for rid, (sev, desc) in RULES.items():
            print(f"{rid}\t{sev}\t{desc}")
        return 0

    if not args.files:
        ap.error("no input files given")

    all_findings, errors = [], []
    for path in args.files:
        p = Path(path)
        try:
            all_findings.extend(lint_file(p, args))
        except Exception as exc:  # never crash on a single bad file
            errors.append(Finding(str(p), 0, 0, 0, "PARSE", "error", str(exc)))

    lines = []
    if args.json:
        lines.append(json.dumps(
            {"version": VERSION,
             "findings": [asdict(f) for f in all_findings + errors]},
            indent=2))
    else:
        for f in all_findings + errors:
            if args.quiet and f.rule != "PARSE":
                continue
            lines.append(f.to_text())
        n_err = sum(1 for f in all_findings + errors if f.severity == "error")
        n_warn = len(all_findings) + len(errors) - n_err
        lines.append(f"{len(all_findings) + len(errors)} finding(s): "
                     f"{n_err} error(s), {n_warn} warning(s)")

    report = "\n".join(lines)
    print(report)
    if args.log:
        Path(args.log).write_text(report + "\n", encoding="utf-8")
    return 2 if errors and not all_findings else 0


if __name__ == "__main__":
    sys.exit(main())
