#!/usr/bin/env python3
"""Siemens SCL/ST naming-convention linter (read-only, PROVISIONAL).

Reads raw Structured Text / SCL files and reports violations of the rules
documented in ./namingConventions.md (NF005..NF014). Files are never
modified; findings are printed to stdout and optionally written to a log
file (--log). Processing continues after unexpected results.

NOTE: provisional implementation - rules will be adjusted at a later date.

Rules
-----
Every finding carries the rule ID of its heading in ./namingConventions.md
(NFxxx), so findings map 1:1 onto the documented rules:

NF005 error    object identifiers (FUNCTION_BLOCK/FUNCTION/PROGRAM/
               CLASS/DATA_BLOCK) are UpperCamelCase; underscores sparingly
               (max three)
NF006 error    code elements are lowerCamelCase without '_' separators
NF007 error    prefixes: formal params unprefixed; VAR_TEMP -> temp;
               static -> stat/ext; instances -> inst/Inst; PLC data types
               -> type ('unpub' not enforced - invisible in raw ST)
NF008 error    constants are UPPER_CASE
NF009 error    identifiers use only [A-Za-z_][A-Za-z0-9_]*
NF010 warning  identifier length <= --max-length (default 24)
NF012 error    hex initializations match type width (WORD=4, etc.)
NF014 warning  formatting: whitespace around operators; no statement
               on the same line after THEN/ELSE (--no-formatting disables)

Not implemented (documented gaps): NF011 (subjective), NF014-1/-3/-5/-6.

Output format
-------------
Each violation is printed as the offending source line, a caret underline at
the error position, a separator, and a machine-readable header:

    This is a ST line with a single <error>.
                                  ^^^^^^^
    ----------------------------------------------
    Violation of Rule NF007 @ line 21, col 5:
    identifier 'maxLen' must start with prefix 'temp'
    Internal type reflected as INT
    ______________________________________________

The 'Internal type reflected as ...' context line is shown for findings on
declarations whose declared type is known; it is omitted when no type applies
(e.g. formatting issues). Parse problems are reported as one-line entries.

Usage
-----
    python3 Siemens/lint.py FILE [FILE...] [--log LOG] [--json] [-q]
        [--max-length N] [--no-formatting] [--list-rules]

Exit codes: 0 = processed (findings may exist), 2 = usage/IO error.
"""

import argparse
import json
import re
import sys
from dataclasses import dataclass, asdict, field
from pathlib import Path

VERSION = "0.2.0"

# Rule IDs match the headings in ./namingConventions.md exactly.
RULES = {
    "NF005": ("error", "objects must be UpperCamelCase"),
    "NF006": ("error", "code elements must be lowerCamelCase"),
    "NF007": ("error", "prefix rules per declaration kind"),
    "NF008": ("error", "constants must be UPPER_CASE"),
    "NF009": ("error", "illegal characters in identifier"),
    "NF010": ("warning", "identifier too long (recommendation)"),
    "NF012": ("error", "hex init width mismatch"),
    "NF014": ("warning", "formatting issue"),
}

# NF012: hex digit count per basic type
HEX_WIDTH = {"WORD": 4, "DWORD": 8, "LWORD": 16, "BYTE": 2, "SINT": 2,
             "USINT": 2, "INT": 2, "UINT": 2, "DINT": 4, "UDINT": 4}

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
    """Parse 'name : TYPE [:= init];' chunks; yields (name, type, init,
    pos, init_pos). pos is the absolute position of the name, init_pos the
    absolute position of the initialization expression (-1 if none)."""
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
        init_pos = -1
        if assign:
            rel = chunk.find(":=") + 2
            while rel < len(chunk) and chunk[rel] in " \t\r\n":
                rel += 1
            init_pos = start + rel
        yield name, type_str.strip(), init.strip(), pos, init_pos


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
# Block context: which POU a VAR section lives in (plain VAR inside a block
# is 'static' per TIA semantics -> stat/ext prefix expected)
# ---------------------------------------------------------------------------
BLOCK_KEYWORDS = ("FUNCTION_BLOCK", "FUNCTION", "PROGRAM", "CLASS",
                  "ORGANIZATION_BLOCK", "DATA_BLOCK")
END_MAP = {
    "FUNCTION_BLOCK": "END_FUNCTION_BLOCK",
    "FUNCTION": "END_FUNCTION",
    "PROGRAM": "END_PROGRAM",
    "CLASS": "END_CLASS",
    "ORGANIZATION_BLOCK": "END_ORGANIZATION_BLOCK",
    "DATA_BLOCK": "END_DATA_BLOCK",
}


def block_ranges(masked: str):
    ranges = []
    for m in re.finditer(r"\b(" + "|".join(BLOCK_KEYWORDS) + r")\b",
                         masked, re.IGNORECASE):
        kind = m.group(1).upper()
        e = re.compile(r"\b" + END_MAP[kind] + r"\b",
                       re.IGNORECASE).search(masked, m.end())
        ranges.append((m.start(), e.start() if e else len(masked), kind))
    return sorted(ranges)


def enclosing_block(pos: int, ranges):
    for start, end, kind in ranges:
        if start <= pos < end:
            return kind
    return None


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


def check_upper_camel(name: str, pos: int, add):
    """NF005: UpperCamelCase object identifier."""
    words = [w for w in name.split("_") if w]
    if not words or not all(w[0].isupper() for w in words):
        add(pos, len(name), "NF005", f"object '{name}' must be UpperCamelCase")
        return
    if name.count("_") > 3:
        add(pos, len(name), "NF005",
            f"object '{name}' uses more than three underscores (sparingly)")


def check_lower_camel(name: str, pos: int, add, type=None):
    """NF006: lowerCamelCase code element, no separators."""
    if "_" in name:
        add(pos, len(name), "NF006",
            f"identifier '{name}' contains '_' separators (not permitted)",
            type=type)
    words = split_words(name)
    if not words:
        return
    if not words[0][0].islower():
        add(pos, len(name), "NF006",
            f"identifier '{name}' must start with a lowercase letter",
            type=type)
    for w in words[1:]:
        if not w[0].isupper():
            add(pos, len(name), "NF006",
                f"identifier '{name}': word '{w}' must start with a capital "
                f"letter", type=type)
            break


def check_prefixed(name: str, prefixes, pos: int, add, type=None):
    """NF007: name starts with one of the prefixes; the remaining
    word(s) are PascalCased (doc example: tempMaxLength)."""
    low = name.lower()
    matched = None
    for p in sorted(prefixes, key=len, reverse=True):
        if low.startswith(p.lower()):
            matched = p
            break
    if matched is None:
        opts = " or ".join(f"'{p}'" for p in prefixes)
        add(pos, len(name), "NF007",
            f"identifier '{name}' must start with prefix {opts}", type=type)
        return
    rest = name[len(matched):]
    if not rest:
        add(pos, len(name), "NF007", f"identifier '{name}' is only the prefix",
            type=type)
        return
    for w in split_words(rest):
        if not w[0].isupper():
            add(pos, len(name), "NF006",
                f"identifier '{name}': word '{w}' after prefix '{matched}' "
                f"must start with a capital letter", type=type)
            break


def check_length(name: str, pos: int, add, opts):
    if len(name) > opts.max_length:
        add(pos, len(name), "NF010",
            f"identifier '{name}' is {len(name)} chars, exceeds the limit "
            f"of {opts.max_length}")


# ---------------------------------------------------------------------------
# NF014 formatting checks (on masked lines: comments/strings are spaces;
# line_start is the absolute position of the line's first character)
# ---------------------------------------------------------------------------
def check_formatting(line: str, line_start: int, add):
    # NF014-4: instruction must start on a new line after THEN/ELSE
    m = re.search(r"\b(THEN|ELSE)\b(.*)$", line)
    if m:
        rest = m.group(2)
        stripped = rest.strip()
        if stripped and not stripped.startswith(";"):
            lead = len(rest) - len(rest.lstrip())
            add(line_start + m.end(1) + lead, len(stripped), "NF014",
                f"instruction after '{m.group(1)}' must start on a new line")
    # NF014-2: whitespace around logical operators
    for m in re.finditer(r"\b(AND|OR|XOR|MOD)\b", line):
        before = line[m.start() - 1] if m.start() else " "
        after = line[m.end()] if m.end() < len(line) else " "
        if before not in " \t" or after not in " \t":
            add(line_start + m.start(), len(m.group(0)), "NF014",
                f"operator '{m.group(1)}' needs whitespace around it")
    # NF014-2: whitespace around symbolic operators
    for m in re.finditer(r":=|<=|>=|<>|[=+\-*/<>]", line):
        before = line[m.start() - 1] if m.start() else " "
        after = line[m.end()] if m.end() < len(line) else " "
        if before in " \t(" or after in " \t)":
            continue
        add(line_start + m.start(), len(m.group(0)), "NF014",
            f"operator '{m.group(0)}' needs whitespace around it")


def check_charset(content: str, start: int, add):
    """NF009: flag declaration runs with illegal characters."""
    off = 0
    for src_line in content.splitlines():
        code = src_line.split(":=")[0]
        if not re.search(r"\bAT\b", code, re.IGNORECASE):
            for m in re.finditer(r"\S+", code):
                run = m.group(0)
                if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", run):
                    continue
                if any(c in "#-$" for c in run) and not run.startswith("%"):
                    add(start + off + m.start(), len(run), "NF009",
                        f"illegal character(s) in '{run}'")
        off += len(src_line) + 1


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


def lint_file(path: Path, opts) -> list:
    text = path.read_text(encoding="utf-8", errors="replace")
    masked = mask_text(text)
    src_lines = text.splitlines()
    type_kinds, block_kinds = collect_context(masked)
    ranges = block_ranges(masked)
    findings = []

    def add(pos: int, length: int, rule: str, message: str, type=None):
        line = line_of(masked, pos)
        col = pos - masked.rfind("\n", 0, pos)  # rfind == -1 -> col = pos+1
        source = src_lines[line - 1] if 1 <= line <= len(src_lines) else ""
        context = [f"Internal type reflected as {type}"] if type else []
        findings.append(Finding(str(path), line, col, length, rule,
                                RULES[rule][0], message, source, context))

    # --- NF014 formatting (whole file) -------------------------------------
    if not opts.no_formatting:
        line_start = 0
        for line in masked.splitlines():
            check_formatting(line, line_start, add)
            line_start += len(line) + 1

    # --- TYPE declarations (PLC data types / structs) -----------------------
    for m in re.finditer(r"\bTYPE\s+([A-Za-z_][A-Za-z0-9_]*)\s*:", masked):
        name = m.group(1)
        pos = m.start(1)
        check_length(name, pos, add, opts)
        end_m = re.compile(r"\bEND_TYPE\b", re.IGNORECASE).search(
            masked, m.end())
        body = masked[m.end(): end_m.start()] if end_m else ""
        if re.match(r"\s*STRUCT\b", body, re.IGNORECASE):
            # PLC data type declaration -> 'type' prefix (NF007)
            check_prefixed(name, ("type",), pos, add)
        # ENUM/ALIAS: no Siemens prefix rule documented (provisional gap)

    # --- block declarations (objects, NF005) --------------------------------
    for m in re.finditer(
            r"\b(FUNCTION_BLOCK|FUNCTION|PROGRAM|CLASS|DATA_BLOCK|"
            r"ORGANIZATION_BLOCK)\s+(?:\"([^\"]+)\"|([A-Za-z_][A-Za-z0-9_]*))",
            masked, re.IGNORECASE):
        if not m.group(3):
            continue  # quoted name: cannot check
        name = m.group(3)
        pos = m.start(3)
        check_upper_camel(name, pos, add)
        check_length(name, pos, add, opts)

    # --- VAR sections --------------------------------------------------------
    for kind, start, content in extract_var_sections(masked):
        check_charset(content, start, add)
        block_kind = enclosing_block(start, ranges)
        for name, type_str, init, pos, init_pos in parse_declarations(content):
            pos += start
            if init_pos >= 0:
                init_pos += start
            check_length(name, pos, add, opts)

            ptype, targ = parse_type(type_str)

            # NF012: hex initialization width
            if init and ptype in ("NAME", "ARRAY", "REFERENCE"):
                hexm = re.search(r"16#([0-9A-Fa-f]+)", init)
                width = HEX_WIDTH.get(targ.upper())
                if hexm and width is not None \
                        and len(hexm.group(1)) != width:
                    hpos = init_pos + hexm.start() if init_pos >= 0 else pos
                    add(hpos, len(hexm.group(0)), "NF012",
                        f"initialization '{hexm.group(0)}' of type "
                        f"'{type_str}' has {len(hexm.group(1))} hex digit(s), "
                        f"expected {width}", type=type_str)

            if kind.endswith("CONSTANT"):
                # NF008: constants UPPER_CASE
                if not re.match(r"^[A-Z][A-Z0-9]*(_[A-Z0-9]+)*$", name):
                    add(pos, len(name), "NF008",
                        f"constant '{name}' must be UPPER_CASE",
                        type=type_str)
                continue

            is_formal = kind in ("VAR_INPUT", "VAR_OUTPUT", "VAR_IN_OUT")
            is_instance = (ptype == "NAME" and block_kinds.get(targ)
                          in ("FUNCTION_BLOCK", "CLASS"))

            if kind == "VAR_TEMP":
                check_prefixed(name, ("temp",), pos, add, type=type_str)
            elif is_instance and not is_formal:
                if not name.lower().startswith("inst"):
                    add(pos, len(name), "NF007",
                        f"instance data '{name}' of type '{type_str}' must "
                        f"start with prefix 'inst'/'Inst'", type=type_str)
            elif kind == "VAR_STAT":
                check_prefixed(name, ("stat", "ext"), pos, add,
                               type=type_str)
            elif kind == "VAR" and block_kind in BLOCK_KEYWORDS \
                    and block_kind != "DATA_BLOCK":
                # plain VAR inside a POU is static (TIA semantics)
                check_prefixed(name, ("stat", "ext"), pos, add,
                               type=type_str)
            else:
                # formal parameters / globals: lowerCamelCase, no prefix
                check_lower_camel(name, pos, add, type=type_str)

    return findings


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Read-only linter for Siemens SCL/ST naming conventions "
                    "(PROVISIONAL).")
    ap.add_argument("files", nargs="*", help="raw ST/SCL source file(s)")
    ap.add_argument("--log", metavar="FILE", help="also write report to FILE")
    ap.add_argument("--json", action="store_true", help="JSON output")
    ap.add_argument("-q", "--quiet", action="store_true",
                    help="only print summary and parse errors")
    ap.add_argument("--max-length", type=int, default=24, metavar="N",
                    help="NF010 identifier length limit (default: 24)")
    ap.add_argument("--no-formatting", action="store_true",
                    help="disable NF014 formatting checks")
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