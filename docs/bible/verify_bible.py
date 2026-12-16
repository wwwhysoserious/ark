#!/usr/bin/env python3
"""Verify every code example in the ark Syntax Bible against the real compiler.

Usage:
    python docs/bible/verify_bible.py                 # verify all chapters (exit 1 on any failure)
    python docs/bible/verify_bible.py 06 07           # only chapters whose file name contains 06 or 07
    python docs/bible/verify_bible.py --coverage      # also (re)write docs/bible/COVERAGE.md
    python docs/bible/verify_bible.py --strict-coverage   # fail if anything in COVERAGE is uncovered
    python docs/bible/verify_bible.py -j 4            # parallel jobs (default: CPU count)

Fenced block tags understood (everything else is ignored):

    ```ark            must pass `ark build --werror` (0 warnings), run, and match the sibling
                      ```output block byte for byte (no output block => no stdout allowed).
    ```ark-error      must FAIL `ark check` (exit 1); stderr must equal the sibling ```error block.
    ```ark-fragment   deliberately partial snippet: never compiled. Counted and listed.
    ```ark-data NAME  verbatim data file NAME written next to the program (input for read()).
    ```output         expected stdout of the preceding ```ark block.
    ```stderr         optional expected stderr of the preceding ```ark block.
    ```error          expected stderr of the preceding ```ark-error block.

Optional directive comments at the very top of an ```ark / ```ark-error block:

    # file: path.ak   the block is a module file written to path.ak (not run); the next
                      non-file block is the main program (main.ak) and can `use` it.
    # args: a b       command-line arguments for the run (shell-style quoting).
    # flags: -I libs  extra flags for `ark` (e.g. -I, -l, --small, --no-bounds).
    # exit: N         expected exit status (default 0; a fatal signal N is reported as 128+N).
    # norun           build only (used for programs that need a network peer or a TTY).
    # expect: text    single-line expected stdout (alternative to a sibling ```output block).

The script uses only the Python standard library and locates the repository relative to itself.
"""
import argparse
import concurrent.futures as cf
import os
import re
import shlex
import subprocess
import sys
import tempfile
from collections import OrderedDict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
ARK = ROOT / "compiler" / "ark"
FENCE = re.compile(r"^(```+)\s*([^\s`]*)\s*(.*)$")
DIRECTIVE = re.compile(r"^# (file|args|flags|exit|norun|expect|cwd)(?::[ ]?(.*))?$")
VERIFIED_TAGS = ("ark", "ark-error")
RUN_TIMEOUT = 30


# ------------------------------------------------------------------ parsing
class Block:
    def __init__(self, path, line, tag, arg, text):
        self.path, self.line, self.tag, self.arg, self.text = path, line, tag, arg, text

    def where(self):
        return f"{self.path.relative_to(ROOT).as_posix()}:{self.line}"


def parse_blocks(path):
    blocks, cur = [], None
    for n, raw in enumerate(path.read_text(encoding="utf-8").split("\n"), 1):
        m = FENCE.match(raw)
        if cur is None:
            if m:
                cur = [m.group(1), m.group(2), m.group(3), n, []]
            continue
        if raw.strip() == cur[0]:
            blocks.append(Block(path, cur[3], cur[1], cur[2].strip(), "\n".join(cur[4])))
            cur = None
        else:
            cur[4].append(raw)
    if cur is not None:
        raise SystemExit(f"{path}:{cur[3]}: unterminated code fence")
    return blocks


def directives(text):
    d = OrderedDict()
    for line in text.split("\n"):
        m = DIRECTIVE.match(line)
        if not m:
            break
        d[m.group(1)] = (m.group(2) or "").strip()
    return d


class Example:
    """A main program (ark / ark-error) with its module files, data files and expectations."""

    def __init__(self, block, files):
        self.block, self.files = block, dict(files)
        self.dir = directives(block.text)
        self.out = None
        self.err = None
        self.stderr = None


def collect(blocks):
    """Group blocks into examples, fragments and stats."""
    examples, frags, modules, datas = [], [], 0, 0
    pending = {}
    i = 0
    while i < len(blocks):
        b = blocks[i]
        if b.tag == "ark-fragment":
            frags.append(b)
        elif b.tag == "ark-data":
            pending[b.arg or "data.txt"] = b.text + "\n"
            datas += 1
        elif b.tag in VERIFIED_TAGS:
            d = directives(b.text)
            if "file" in d:
                if b.tag != "ark":
                    raise SystemExit(f"{b.where()}: '# file:' blocks must use the ark tag")
                pending[d["file"]] = b.text + "\n"
                modules += 1
            else:
                ex = Example(b, pending)
                pending = {}
                j = i + 1
                while j < len(blocks) and blocks[j].tag in ("output", "stderr", "error"):
                    t = blocks[j].tag
                    if t == "output":
                        ex.out = blocks[j].text
                    elif t == "stderr":
                        ex.stderr = blocks[j].text
                    else:
                        ex.err = blocks[j].text
                    j += 1
                i = j - 1
                examples.append(ex)
        i += 1
    return examples, frags, modules, datas


# ------------------------------------------------------------------ running
def run_ark(args, cwd):
    return subprocess.run([str(ARK), *args], cwd=cwd, capture_output=True, text=True, timeout=120)


def norm_status(rc):
    return 128 - rc if rc < 0 else rc


def check_example(ex):
    """Return (ok, message)."""
    b, d = ex.block, ex.dir
    flags = shlex.split(d.get("flags", ""))
    with tempfile.TemporaryDirectory(prefix="bible_") as td:
        wd = Path(td)
        for name, text in ex.files.items():
            p = wd / name
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(text, encoding="utf-8")
        (wd / "main.ak").write_text(b.text + "\n", encoding="utf-8")
        if b.tag == "ark-error":
            r = run_ark(["check", *flags, "main.ak"], wd)
            if ex.err is None:
                return False, "ark-error block needs a following ```error block"
            if r.returncode != 1:
                return False, f"expected `ark check` to fail with exit 1, got {r.returncode}\nstdout: {r.stdout!r}"
            got = r.stderr.rstrip("\n")
            if got != ex.err:
                return False, f"diagnostic mismatch\n  expected: {ex.err!r}\n  got:      {got!r}"
            return True, ""
        # ark: build with --werror, then run
        r = run_ark(["build", "--werror", *flags, "main.ak", "-o", "prog"], wd)
        if r.returncode != 0:
            return False, f"build failed (exit {r.returncode}): {r.stderr.strip()}"
        if r.stderr.strip():
            return False, f"build printed warnings: {r.stderr.strip()}"
        if "norun" in d:
            return True, ""
        exp = ex.out
        if "expect" in d:
            exp = d["expect"]
        exp_bytes = (exp + "\n") if exp not in (None, "") else ""
        try:
            p = subprocess.run([str(wd / "prog"), *shlex.split(d.get("args", ""))], cwd=wd,
                               capture_output=True, timeout=RUN_TIMEOUT)
        except subprocess.TimeoutExpired:
            return False, "program timed out"
        want_rc = int(d.get("exit", "0"))
        rc = norm_status(p.returncode)
        out = p.stdout.decode("utf-8", "replace")
        if rc != want_rc:
            return False, f"exit status {rc}, expected {want_rc}\nstdout: {out!r}\nstderr: {p.stderr.decode('utf-8', 'replace')!r}"
        if out != exp_bytes:
            return False, f"stdout mismatch\n  expected: {exp_bytes!r}\n  got:      {out!r}"
        if ex.stderr is not None:
            es = p.stderr.decode("utf-8", "replace")
            if es != ex.stderr + "\n":
                return False, f"stderr mismatch\n  expected: {ex.stderr + chr(10)!r}\n  got:      {es!r}"
        return True, ""


# ------------------------------------------------------------------ static checks
SLUG_STRIP = re.compile(r"[^\w\- ]", re.U)


def slug(heading):
    h = re.sub(r"`", "", heading.strip().lower())
    h = re.sub(r"<[^>]+>", "", h)
    h = SLUG_STRIP.sub("", h)
    return h.replace(" ", "-")


def headings(path):
    out, seen, infence = set(), {}, False
    for line in path.read_text(encoding="utf-8").split("\n"):
        if line.startswith("```"):
            infence = not infence
        if infence:
            continue
        m = re.match(r"^#{1,6}\s+(.*?)\s*#*$", line)
        if m:
            s = slug(m.group(1))
            n = seen.get(s, 0)
            seen[s] = n + 1
            out.add(s if n == 0 else f"{s}-{n}")
    return out


LINK = re.compile(r"\[[^\]]*\]\(([^)\s]+)\)")


def static_checks(md_files):
    """ASCII-only code blocks, no private paths, resolvable relative links and anchors."""
    problems = []
    anchors = {}
    for p in md_files:
        text = p.read_text(encoding="utf-8")
        for bad in ("/ro" + "ot/", "her" + "mes", "/ho" + "me/"):
            if bad in text:
                problems.append(f"{p.name}: contains forbidden text {bad!r}")
        for b in parse_blocks(p):
            if not b.text.isascii():
                problems.append(f"{b.where()}: non-ASCII character in code block")
        stripped = re.sub(r"```.*?```", "", text, flags=re.S)
        for m in LINK.finditer(stripped):
            tgt = m.group(1)
            if re.match(r"^[a-z]+:", tgt):
                continue
            path_part, _, frag = tgt.partition("#")
            dest = (p.parent / path_part).resolve() if path_part else p
            if not dest.exists():
                problems.append(f"{p.name}: broken link {tgt}")
                continue
            if frag and dest.suffix == ".md":
                if dest not in anchors:
                    anchors[dest] = headings(dest)
                if frag not in anchors[dest]:
                    problems.append(f"{p.name}: missing anchor {tgt}")
    return problems


# ------------------------------------------------------------------ coverage
def strip_code(src):
    """Return (code, interp): code with comments removed and strings blanked to "", plus the
    expression text found inside {...} interpolations."""
    out, interp = [], []
    i, n = 0, len(src)

    def string(i):
        # src[i] == '"'; returns index after closing quote
        i += 1
        while i < n and src[i] != '"' and src[i] != "\n":
            if src[i] == "\\":
                i += 2
                continue
            if src[i] == "{":
                depth, j = 1, i + 1
                while j < n and depth:
                    if src[j] == '"':
                        j = string(j)
                        continue
                    depth += src[j] == "{"
                    depth -= src[j] == "}"
                    j += 1
                interp.append(src[i + 1:j - 1])
                i = j
                continue
            i += 1
        return i + 1

    while i < n:
        c = src[i]
        if c == "#":
            while i < n and src[i] != "\n":
                i += 1
        elif c == '"':
            i = string(i)
            out.append('""')
        elif c == "'":
            j = i + 1
            while j < n and src[j] != "'" and src[j] != "\n":
                j += 2 if src[j] == "\\" else 1
            out.append("'c'")
            i = j + 1
        else:
            out.append(c)
            i += 1
    return "".join(out), "\n".join(interp)


TOKEN = re.compile(
    r"or=|\+\+|--|<<|>>|<=|>=|==|!=|\+=|-=|\*=|/=|%=|\|=|&=|\^=|\.\.|[A-Za-z_][A-Za-z_0-9]*|\d+(?:\.\d+)?(?:e[-+]?\d+)?u?|[-+*/%&|^<>=?.:,()\[\]{}!]")
WORDS_BEFORE_UNARY = {"and", "or", "not", "in", "if", "else", "ret", "err", "elif", "while", "match", "for"}


def tokens(code):
    return TOKEN.findall(code)


def operator_set(code):
    ops = set()
    toks = tokens(code)
    prev = None
    for t in toks:
        if t in ("-", "*", "&"):
            unary = prev is None or (prev in "([,=:" and prev != "") or prev in WORDS_BEFORE_UNARY or \
                prev in ("+=", "-=", "*=", "/=", "%=", "|=", "&=", "^=", "or=", "==", "!=", "<", ">", "<=", ">=",
                         "+", "-", "*", "/", "%", "<<", ">>", "|", "^", "&", "..", "?")
            ops.add(("unary " if unary else "") + t)
        elif not re.match(r"[A-Za-z_\d]", t):
            ops.add(t)
        elif t in ("and", "or", "not", "in", "or="):
            ops.add(t)
        prev = t
    return ops


KEYWORDS_FALLBACK = "fn type use extern finally if elif else for while match in ret err break continue scope new and or not true false nil int long uint ulong byte real bool str map".split()


def load_keywords():
    p = ROOT / "spec" / "keywords.md"
    kws = []
    if p.exists():
        for line in p.read_text(encoding="utf-8").split("\n"):
            m = re.match(r"^\| `([a-z]+)` \|.*\| KEEP \|$", line)
            if m:
                kws.append(m.group(1))
    return kws or KEYWORDS_FALLBACK


def load_prelude():
    names = []
    for p in sorted((ROOT / "core").rglob("*.ak")):
        for line in p.read_text(encoding="utf-8").split("\n"):
            m = re.match(r"^fn ([a-z_]+)", line)
            if m and m.group(1) not in names:
                names.append(m.group(1))
            m = re.match(r"^([a-z_]+) \[\]str", line)
            if m and m.group(1) not in names:
                names.append(m.group(1))
    for extra in ("len", "str"):
        if extra not in names:
            names.append(extra)
    return names


ERROR_CODES = ([f"S{i}" for i in range(1, 7)] + [f"E{i}" for i in range(1, 17)] + ["B1", "B2", "M1", "X1", "U1", "U2", "U3"])

OPERATORS = [
    "+", "-", "*", "/", "%", "<<", ">>", "&", "^", "|", "==", "!=", "<", "<=", ">", ">=",
    "and", "or", "not", "in", "..", "unary -", "unary *", "unary &", "?", ".", ":", ",", "(", ")", "[", "]",
    "=", "+=", "-=", "*=", "/=", "%=", "|=", "&=", "^=", "or=", "++", "--",
]

# grammar production -> predicate over (code, interp, raw) of all verified blocks (each block separately,
# the production counts as covered when at least one verified block satisfies it)
def _rx(p, flags=re.M):
    r = re.compile(p, flags)
    return lambda code, interp, raw: bool(r.search(code))


PRODUCTIONS = OrderedDict([
    ("file (top-level statements = implicit main)", lambda c, i, r: bool(re.search(r"^print\b", c, re.M))),
    ("item: use", _rx(r"^use [a-z_/.]+$")),
    ("use: dotted path", _rx(r"^use [a-z_]+\.[a-z_]+$")),
    ("use: slash path", _rx(r"^use [a-z_]+/[a-z_]+$")),
    ("extern + sig", _rx(r'^extern ""[^\n]*\n +fn [a-z0-9_]+\(')),
    ("extern with library list", _rx(r'^extern "" ""')),
    ("typedef: struct (fields)", _rx(r"^type [A-Z]\w*\n +\w+ \w")),
    ("typedef: field default (= expr)", _rx(r"^type [A-Z]\w*\n(?: +\w+ [^\n]+\n)* +\w+ [\w\[\]*]+ = ")),
    ("typedef: sum type with payloads", _rx(r"^type \w+ = \w+ \w+ \| ")),
    ("variant without payload", _rx(r"^type \w+ = .*\b[A-Z]\w*( \||$)")),
    ("func: untyped params, block body", _rx(r"^fn \w+ \w+(, \w+)*\n")),
    ("func: parenthesised params", _rx(r"^fn \w+\(")),
    ("func: '= expr' body", _rx(r"^fn \w+[^\n]* = ")),
    ("func: no params", _rx(r"^fn \w+\n")),
    ("param: default value", _rx(r"^fn \w+[ (][^\n=]*\w+ (?:\w+ )?= \S")),
    ("param: typed", _rx(r"^fn \w+\((?:\w+ [\w\[\]*]+)")),
    ("rtype: explicit return type", _rx(r"^fn \w+\([^)]*\) [\w\[\]*]+!?( =|$)")),
    ("rtype: T! fallible", _rx(r"^fn \w+\([^)]*\) [\w\[\]*]*!")),
    ("block (indentation)", _rx(r"^ \S")),
    ("body: inline simple statement", _rx(r"^\s*(?:if|while|for|elif|else)\b[^\n]*\S [a-z]\w* [^\n]*$")),
    ("type: primitives", _rx(r"\b(?:int|long|uint|ulong|byte|real|bool|str)\b")),
    ("type: []T slice", _rx(r"\[\]\w")),
    ("type: [N]T array", _rx(r"\[\d+\][a-z]")),
    ("type: map[K]V", _rx(r"\bmap\[\w+\]\w")),
    ("type: pointer *T", _rx(r"\*[A-Za-z]\w*(?:\n| =|\)|,)")),
    ("type: module-qualified (mod.T)", _rx(r"\b[a-z]\w*\.[A-Z]\w*")),
    ("stmt: if", _rx(r"^\s*if\b")),
    ("stmt: elif", _rx(r"^\s*elif\b")),
    ("stmt: else", _rx(r"^\s*else\b")),
    ("stmt: while", _rx(r"^\s*while\b")),
    ("stmt: for (bare, infinite)", _rx(r"^\s*for$")),
    ("stmt: for v in coll", _rx(r"^\s*for \w+ in [^.\n]*$|^\s*for \w+ in \w+")),
    ("stmt: for i, v in coll", _rx(r"^\s*for \w+, \w+ in")),
    ("stmt: for i in a..b", _rx(r"^\s*for \w+ in [^\n]*\.\.")),
    ("stmt: for i in n", _rx(r"^\s*for \w+ in (?:\d+|\w+)(?: |$)")),
    ("stmt: scope (ambient)", _rx(r"^\s*scope$")),
    ("stmt: scope a (named arena)", _rx(r"^\s*scope \w+$")),
    ("stmt: finally", _rx(r"^\s*finally\b")),
    ("stmt: expr else block", _rx(r"\belse$")),
    ("stmt: match (statement)", _rx(r"^\s*match [^\n]+\n +[^\n]+: [^\n]*\n")),
    ("pattern: literal / expr", _rx(r"^\s*(?:\"\"|\d+|'c'|true|false): ", re.M)),
    ("pattern: variant binding", _rx(r"^\s+[A-Z]\w* \w+: ")),
    ("pattern: payload-less variant", _rx(r"^\s+[A-Z]\w*: ")),
    ("match else arm", _rx(r"^\s*else: ")),
    ("simple: assignment / inferred declaration", _rx(r"^\s*\w+ = ")),
    ("simple: multiple assignment (a, b = ...)", _rx(r"^\s*\w+, \w+ = ")),
    ("simple: zero declaration (n, o int)", _rx(r"^\s*\w+(?:, \w+)* (?:int|long|uint|ulong|byte|real|bool|str|\[[^\]]*\]\w+|map\[\w+\]\w+)$")),
    ("simple: typed declaration with initialiser", _rx(r"^\s*\w+ (?:int|long|uint|ulong|byte|real|bool|str|\[[^\]]*\]\w+) = ")),
    ("simple: x++ / x--", _rx(r"^\s*[\w.\[\]]+(?:\+\+|--)$")),
    ("simple: ret", _rx(r"\bret\b")),
    ("simple: ret value", _rx(r"\bret [^\n]+")),
    ("simple: err", _rx(r"\berr$|\berr\n")),
    ("simple: err message", _rx(r'\berr ""')),
    ("simple: break", _rx(r"\bbreak\b")),
    ("simple: continue", _rx(r"\bcontinue\b")),
    ("simple: call without parentheses", _rx(r"^\s*[a-z_]\w*(?:\.\w+)* [\w\"'\[]")),
    ("assignop (+= -= *= /= |= &= or=)", _rx(r"(?:\+=|-=|\*=|/=|\|=|&=|or=)")),
    ("assignop: %= and ^=", _rx(r"(?:%=|\^=)")),
    ("lvalue: index / field / deref", _rx(r"^\s*(?:\w+\[[^\]]+\]|\w+\.\w+|\*\w+) (?:=|\+=)")),
    ("lvalue: call result (find(m, k) = o)", _rx(r"^\s*\w+\([^)]*\) = ")),
    ("expr: else fallback", _rx(r"\)\s+else\s+[^\n]")),
    ("expr: else ret / break / continue / err", _rx(r"\belse (?:ret|break|continue|err)\b")),
    ("tern: a if c else b", _rx(r"\S+ if [^\n]+ else [^\n]+")),
    ("or / and / not", _rx(r"\bnot\b")),
    ("cmp: in", _rx(r"\bin\b[^\n]*\n|\bin \w+")),
    ("bor / bxor / band", _rx(r"[\w)\]] [|^&] [\w(]")),
    ("shift", _rx(r"<<|>>")),
    ("sum / prod", _rx(r"[\w)\]] [-+] [\w(]")),
    ("unary: - / * / &", _rx(r"(?:[(=,] ?|^)[-*&][\w(]")),
    ("postfix: call with parentheses", _rx(r"\w\(")),
    ("postfix: index", _rx(r"\w\[[^\]]+\]")),
    ("postfix: slice a..b / ..b / a..", _rx(r"\[[^\]]*\.\.[^\]]*\]")),
    ("postfix: field / UFCS method", _rx(r"\w\.\w")),
    ("postfix: ? (propagate)", _rx(r"\)\?")),
    ("postfix: ++ inside an index (s[o++])", _rx(r"\[\w+\+\+\]")),
    ("primary: INT", _rx(r"\b\d+\b")),
    ("primary: INT with u suffix", _rx(r"\b\d+u\b")),
    ("primary: REAL", _rx(r"\b\d+\.\d+|\b\d+e[-+]?\d+")),
    ("primary: STRING", lambda c, i, r: '""' in c),
    ("primary: CHAR", _rx(r"'c'")),
    ("primary: true / false / nil", _rx(r"\b(?:true|false|nil)\b")),
    ("primary: parenthesised expr", _rx(r"\(\s*[\w\"]")),
    ("primary: array literal", _rx(r"[=(,] ?\[[^\]\n]+\]")),
    ("primary: comprehension", _rx(r"\[[^\]\n]+ for \w+ in [^\]\n]+\]")),
    ("primary: struct literal", _rx(r"\b[A-Z]\w*\{")),
    ("primary: map literal", _rx(r"map\[\w+\]\w+\{")),
    ("primary: new T", _rx(r"\bnew [A-Z]\w*")),
    ("primary: new [n]T", _rx(r"\bnew \[[^\]]+\]")),
    ("primary: new T in a", _rx(r"\bnew [^\n]* in \w+")),
    ("primary: match expression", _rx(r"= match [^\n]+\n")),
    ("primary: range a..b", _rx(r"\w \.\.|\d\.\.\d|\w\.\.\w")),
    ("string: interpolation", lambda c, i, r: bool(re.search(r'(?<!\\)\{[^{}]+\}', re.sub(r"\\.", "", r)))),
    ("string: format spec {x:.2}", lambda c, i, r: bool(re.search(r"\{[^{}\"]+:[-.\d]+[a-z]?\}", r))),
    ("string: escapes (\\n \\t \\xHH \\{)", lambda c, i, r: bool(re.search(r"\\(?:n|t|x[0-9A-Fa-f]{2}|\{)", r))),
])


def coverage(all_ok_blocks):
    """all_ok_blocks: list of (tag, raw_text, expected_error_codes) for blocks that verified OK."""
    kws, prelude = load_keywords(), load_prelude()
    kw_seen, op_seen, fn_seen, code_seen = set(), set(), set(), set()
    prod_seen = {k: False for k in PRODUCTIONS}
    for tag, raw, err in all_ok_blocks:
        code, interp = strip_code(raw)
        toks = set(tokens(code)) | set(tokens(interp))
        kw_seen |= {k for k in kws if k in toks}
        fn_seen |= {f for f in prelude if f in toks}
        op_seen |= operator_set(code) | operator_set(interp)
        if err:
            code_seen |= set(re.findall(r"^([A-Z]+\d*)@", err, re.M))
        for name, pred in PRODUCTIONS.items():
            if not prod_seen[name]:
                try:
                    prod_seen[name] = pred(code, interp, raw)
                except re.error:
                    pass
        if tag == "ark" and re.search(r"^\s*ret\s*$", code, re.M):
            pass
    # operators that need an extra signal: ':' format/struct/match is always present when used
    return {
        "keywords": [(k, k in kw_seen) for k in kws],
        "operators": [(o, o in op_seen) for o in OPERATORS],
        "prelude": [(f, f in fn_seen) for f in prelude],
        "errors": [(c, c in code_seen) for c in ERROR_CODES],
        "productions": list(prod_seen.items()),
    }


def render_coverage(cov):
    lines = ["# Coverage of verified examples", "",
             "Generated by `python docs/bible/verify_bible.py --coverage`. An item counts as covered when it appears in at least one",
             "example that was compiled (and, for diagnostics, produced the exact error shown) by the verifier. Do not edit by hand.", ""]
    total = covered = 0
    summary = []
    for key, title in (("keywords", "Keywords"), ("operators", "Operators"), ("prelude", "Prelude (`core/`) names"),
                       ("errors", "Diagnostic codes (S1..U3)"), ("productions", "Grammar productions (`spec/grammar.ebnf`)")):
        items = cov[key]
        c = sum(1 for _, ok in items if ok)
        total += len(items)
        covered += c
        summary.append((title, c, len(items)))
    lines += ["| Category | Covered | Total | % |", "|---|---:|---:|---:|"]
    for t, c, n in summary:
        lines.append(f"| {t} | {c} | {n} | {100.0 * c / n:.0f}% |")
    lines.append(f"| **All** | **{covered}** | **{total}** | **{100.0 * covered / total:.1f}%** |")
    lines.append("")
    for key, title in (("keywords", "Keywords"), ("operators", "Operators"), ("prelude", "Prelude names"),
                       ("errors", "Diagnostic codes"), ("productions", "Grammar productions")):
        items = cov[key]
        missing = [n for n, ok in items if not ok]
        lines.append(f"## {title}")
        lines.append("")
        if missing:
            lines.append("**UNCOVERED:** " + ", ".join(f"`{m}`" for m in missing))
        else:
            lines.append("All covered.")
        lines.append("")
        lines.append("<details><summary>Full list</summary>")
        lines.append("")
        lines.append(", ".join(("`%s`" if ok else "~~`%s`~~") % n for n, ok in items))
        lines.append("")
        lines.append("</details>")
        lines.append("")
    return "\n".join(lines), covered, total


# ------------------------------------------------------------------ main
def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("only", nargs="*", help="substrings of chapter file names to verify")
    ap.add_argument("--coverage", action="store_true", help="write docs/bible/COVERAGE.md")
    ap.add_argument("--strict-coverage", action="store_true", help="fail when coverage is below 100%%")
    ap.add_argument("-j", "--jobs", type=int, default=os.cpu_count() or 2)
    args = ap.parse_args()

    all_md = sorted(HERE.glob("*.md"))
    all_md = [p for p in all_md if p.name != "COVERAGE.md"]
    md = [p for p in all_md if not args.only or any(s in p.name for s in args.only)]
    examples, frags, mods, datas = [], [], 0, 0
    for p in md:
        e, f, m, d = collect(parse_blocks(p))
        examples += e
        frags += f
        mods += m
        datas += d

    print(f"verifying {len(examples)} programs, {mods} module files, {datas} data files, {len(frags)} fragments "
          f"from {len(md)} files with {args.jobs} jobs", flush=True)
    failures = []
    ok_blocks = []
    with cf.ThreadPoolExecutor(max_workers=max(1, args.jobs)) as pool:
        results = list(pool.map(check_example, examples))
    for ex, (ok, msg) in zip(examples, results):
        tag = ex.block.tag
        if ok:
            print(f"PASS {ex.block.where()} [{tag}]")
            files_text = "\n".join(ex.files.values()) if tag == "ark" else ""
            ok_blocks.append((tag, files_text + "\n" + ex.block.text, ex.err if tag == "ark-error" else None))
        else:
            print(f"FAIL {ex.block.where()} [{tag}]\n     " + msg.replace("\n", "\n     "))
            failures.append(ex.block.where())

    problems = static_checks(md)
    for pr in problems:
        print("FAIL static: " + pr)
        failures.append(pr)

    by_tag = {"ark": 0, "ark-error": 0}
    for ex in examples:
        by_tag[ex.block.tag] += 1
    print()
    print(f"ark: {by_tag['ark']}   ark-error: {by_tag['ark-error']}   ark-fragment: {len(frags)}   "
          f"module files: {mods}   data files: {datas}")
    for fr in frags:
        print(f"  fragment {fr.where()}")

    rc = 1 if failures else 0
    if args.coverage or args.strict_coverage:
        # coverage is always computed over the whole book, whatever subset was verified
        if args.only:
            print("note: --coverage with a subset only reflects the selected files")
        cov = coverage(ok_blocks)
        text, covered, total = render_coverage(cov)
        if args.coverage and not args.only:
            (HERE / "COVERAGE.md").write_text(text + "\n", encoding="utf-8")
            print(f"wrote docs/bible/COVERAGE.md")
        pct = 100.0 * covered / total
        print(f"coverage: {covered}/{total} = {pct:.1f}%")
        for key in cov:
            miss = [n for n, ok in cov[key] if not ok]
            if miss:
                print(f"  uncovered {key}: {', '.join(miss)}")
        if args.strict_coverage and covered != total:
            rc = 1
    if failures:
        print(f"\n{len(failures)} FAILURE(S)")
    else:
        print("\nALL PASS")
    return rc


if __name__ == "__main__":
    sys.exit(main())
