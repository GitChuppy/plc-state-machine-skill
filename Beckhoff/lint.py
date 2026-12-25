#!/usr/bin/env python3
"""Beckhoff ST naming-convention linter (read-only).

Reads raw Structured Text (ST) files and reports violations of the naming
conventions documented in ./namingConventions.md. Files are never modified;
findings are printed to stdout and optionally written to a log file (--log).
Processing continues after unexpected results (a parse problem is reported
as a finding, not a crash).

Rules
-----
BCK001 error   variables must start with the prefix of their declared type
               (type table in namingConventions.md); skipped when the type
               cannot be resolved or the type requires no prefix (PROGRAM,
               CHAR/WCHAR)
BCK002 warning identifiers contain '_' delimiters ("usually, no delimiters
               such as '_' are used between the words"); disable with
               --allow-underscores
BCK003 error   in multi-word identifiers, the first letter of each word must
               be capitalized (CamelCase); single-word identifiers are free

Output format
-------------
Each violation is printed as the offending source line, a caret underline at
the error position, a separator, and a machine-readable header:

    This is a ST line with a single <error>.
                                  ^^^^^^^
    ----------------------------------------------
    Violation of Rule BCK001 @ line 8, col 5:
    variable 'enable' of type 'BOOL' must start with prefix 'b'
    Internal type reflected as BOOL
    ______________________________________________

The 'Internal type reflected as ...' context line is shown for findings on
declarations whose declared type is known; it is omitted when no type applies.
Parse problems are reported as one-line entries.

Usage
-----
    python3 Beckhoff/lint.py FILE [FILE...] [--log LOG] [--json] [-q]
        [--allow-underscores] [--list-rules]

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
    "BCK001": ("error", "variables must start with their type prefix"),
    "BCK002": ("warning", "identifier contains '_' delimiters"),
    "BCK003": ("error", "each word of a multi-word identifier must be capitalized"),
}

# Type -> name prefix (type table in namingConventions.md); None = no prefix
TYPE_PREFIX = {
    "ENUM": "e", "ARRAY": "a", "STRUCT": "st", "REFERENCE": "ref",
    "FUNCTION_BLOCK": "fb", "PROGRAM": None,
    "BOOL": "b", "SINT": "n", "INT": "n", "DINT": "n", "LINT": "n",
    "USINT": "n", "UINT": "n", "UDINT": "n", "ULINT": "n",
    "REAL": "f", "LREAL": "f", "TIME": "t", "LTIME": "t",
    "DATE": "d", "LDATE": "d", "TIME_OF_DAY": "td", "LTIME_OF_DAY": "td",
    "DATE_AND_TIME": "DT", "LDATE_AND_TIME": "DT",
    "STRING": "s", "WSTRING": "ws", "CHAR": None, "WCHAR": None,
    "BYTE": "n", "WORD": "n", "DWORD": "n", "LWORD": "n",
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
    offset = 0
    for chunk in content.split(";"):
        start = offset
        offset += len(chunk) + 1
        m = DECL_RE.match(chunk.strip())
        if not m:
            continue
        rest = m.group("rest")
        assign = re.search(r":=", rest)
        type_str, init = (rest[: assign.start()], rest[assign.end():]) \
            if assign else (rest, "")
        name = m.group("name")
        yield name, type_str.strip(), init.strip(), start + chunk.find(name)


def parse_type(type_str: str):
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
# Naming helpers
# ---------------------------------------------------------------------------
def split_words(name: str):
    """Split an identifier into words (camelCase + underscore aware)."""
    words = []
    for part in name.split("_"):
        if not part:
            continue
        cur = ""
        for ch in part:
            if cur:
                prev = cur[-1]
                if prev.islower() and ch.isupper():
                    words.append(cur)
                    cur = ch
                    continue
                if prev.isupper() and ch.islower() and len(cur) > 1:
                    words.append(cur[:-1])
                    cur = cur[-1] + ch
                    continue
            cur += ch
        words.append(cur)
    return words


def strip_type_prefix(name: str):
    """Remove the longest known type prefix (case-insensitive) from a name."""
    best = ""
    for prefix in TYPE_PREFIX.values():
        if prefix and len(prefix) > len(best) \
                and name.lower().startswith(prefix.lower()):
            best = prefix
    return name[len(best):] if best else name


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
    t = type_name.upper()
    if t in TYPE_PREFIX:
        return TYPE_PREFIX[t]
    if t in type_kinds:
        kind = type_kinds[t]
        if kind == "ENUM":
            return TYPE_PREFIX["ENUM"]
        if kind == "STRUCT":
            return TYPE_PREFIX["STRUCT"]
        return None
    if t in block_kinds:
        return TYPE_PREFIX.get(block_kinds[t])
    return None


def check_casing(name: str, pos: int, add, opts, type=None):
    """BCK002 (underscores) + BCK003 (capitalized words) for one identifier."""
    if "_" in name and not opts.allow_underscores:
        add(pos, len(name), "BCK002",
            f"identifier '{name}' contains '_' delimiters", type=type)
    remainder = strip_type_prefix(name)
    words = split_words(remainder)
    if len(words) > 1:
        for w in words:
            if not w[0].isupper():
                add(pos, len(name), "BCK003",
                    f"identifier '{name}': word '{w}' must start with a "
                    f"capital letter", type=type)
                break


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

            # BCK001 type prefix
            if kind != "VAR_CONSTANT":
                if ptype == "ARRAY":
                    exp = TYPE_PREFIX["ARRAY"]
                elif ptype == "STRUCT":
                    exp = TYPE_PREFIX["STRUCT"]
                elif ptype == "REFERENCE":
                    exp = TYPE_PREFIX["REFERENCE"]
                else:
                    exp = expected_type_prefix(targ, type_kinds, block_kinds)
                if exp and not name.lower().startswith(exp.lower()):
                    add(pos, len(name), "BCK001",
                        f"variable '{name}' of type '{type_str}' must start "
                        f"with prefix '{exp}'", type=type_str)

            check_casing(name, pos, add, opts, type=type_str)

    # block / type declarations: casing rules apply (no prefix required for
    # PROGRAM per the table)
    for m in re.finditer(
            r"\b(?:FUNCTION_BLOCK|PROGRAM|CLASS)\s+(?:\"([^\"]+)\"|"
            r"([A-Za-z_][A-Za-z0-9_]*))", masked, re.IGNORECASE):
        name = m.group(1) or m.group(2)
        npos = m.start(1) if m.group(1) else m.start(2)
        check_casing(name, npos, add, opts)
    for m in re.finditer(r"\bTYPE\s+([A-Za-z_][A-Za-z0-9_]*)\s*:", masked):
        check_casing(m.group(1), m.start(1), add, opts)

    return findings


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Read-only linter for Beckhoff ST naming conventions.")
    ap.add_argument("files", nargs="*", help="raw ST source file(s)")
    ap.add_argument("--log", metavar="FILE", help="also write report to FILE")
    ap.add_argument("--json", action="store_true", help="JSON output")
    ap.add_argument("-q", "--quiet", action="store_true",
                    help="only print summary and parse errors")
    ap.add_argument("--allow-underscores", action="store_true",
                    help="disable BCK002 (underscore delimiter warning)")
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
        except Exception as exc:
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
