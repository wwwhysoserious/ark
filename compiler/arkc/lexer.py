"""Lexer: indentation blocks (any consistent unit, canonical one space), tokens with line:col."""
from .errors import CompileError

KEYWORDS = frozenset(
    "fn type use extern finally if elif else for while match in ret err break continue scope new "
    "and or not true false nil int long uint ulong byte real bool str map".split())
TYPE_KW = frozenset("int long uint ulong byte real bool str".split())
OPS3 = ("<<=", ">>=")
OPS2 = ("..", "++", "--", "+=", "-=", "*=", "/=", "%=", "|=", "&=", "^=", "==", "!=", "<=", ">=", "<<", ">>")
OPS1 = "+-*/%&|^<>=.,:()[]{}?!"
ESC = {"n": 10, "t": 9, "r": 13, "0": 0, "\\": 92, '"': 34, "'": 39, "{": 123, "}": 125}


class Tok:
    __slots__ = ("kind", "val", "line", "col", "sp")

    def __init__(self, kind, val, line, col, sp=False):
        self.kind, self.val, self.line, self.col, self.sp = kind, val, line, col, sp

    def __repr__(self):
        return f"{self.kind}:{self.val!r}@{self.line}:{self.col}"


class Interp:
    """An interpolation `{src:fmt}` inside a string literal."""
    __slots__ = ("src", "fmt", "line", "col")

    def __init__(self, src, fmt, line, col):
        self.src, self.fmt, self.line, self.col = src, fmt, line, col


def _skip_str(s, i, q):
    """s[i] is just after an opening quote q; return index after the closing quote (or -1)."""
    n = len(s)
    while i < n:
        c = s[i]
        if c == "\\":
            i += 2
            continue
        if c == q:
            return i + 1
        i += 1
    return -1


class Lexer:
    def __init__(self, text, line0=1, col0=1, inline=False):
        self.text, self.line0, self.col0, self.inline = text, line0, col0, inline

    def error(self, code, line, col, msg):
        return CompileError(code, line, col, msg)

    def tokens(self):
        out = []
        unit = None  # (char, n)
        levels = [0]
        lines = self.text.split("\n")
        for ln, raw in enumerate(lines, self.line0):
            if raw.endswith("\r"):
                raw = raw[:-1]
            k = 0
            while k < len(raw) and raw[k] in " \t":
                k += 1
            body = raw[k:]
            if not body or body[0] == "#":
                continue
            ws = raw[:k]
            colbase = self.col0 if (ln == self.line0) else 1
            if not self.inline:
                if " " in ws and "\t" in ws:
                    raise self.error("S3", ln, 1, "mixed tab/space indent")
                if ws:
                    ch = ws[0]
                    if unit is None:
                        unit = (ch, len(ws))
                    if ch != unit[0] or len(ws) % unit[1]:
                        raise self.error("S3", ln, 1, "inconsistent indent")
                    lvl = len(ws) // unit[1]
                else:
                    lvl = 0
                if lvl > levels[-1]:
                    if lvl != levels[-1] + 1:
                        raise self.error("S3", ln, 1, "indent jumps more than one level")
                    levels.append(lvl)
                    out.append(Tok("indent", None, ln, k + 1))
                else:
                    while lvl < levels[-1]:
                        levels.pop()
                        out.append(Tok("dedent", None, ln, k + 1))
                    if lvl != levels[-1]:
                        raise self.error("S3", ln, 1, "inconsistent dedent")
            self._line(body, ln, k + colbase, out)
            out.append(Tok("nl", None, ln, len(raw) + colbase))
        last = self.line0 + len(lines)
        while len(levels) > 1:
            levels.pop()
            out.append(Tok("dedent", None, last, 1))
        out.append(Tok("eof", None, last, 1))
        return out

    def _line(self, s, ln, col0, out):
        i, n, sp = 0, len(s), False
        while i < n:
            c = s[i]
            col = col0 + i
            if c in " \t":
                i += 1
                sp = True
                continue
            if c == "#":
                break
            if c.isdigit():
                i = self._number(s, i, ln, col0, out, sp)
            elif c.isalpha() or c == "_":
                j = i
                while j < n and (s[j].isalnum() or s[j] == "_"):
                    j += 1
                w = s[i:j]
                if w == "or" and s[j:j + 1] == "=" and s[j + 1:j + 2] != "=":
                    out.append(Tok("op", "or=", ln, col, sp))
                    j += 1
                elif w in KEYWORDS:
                    out.append(Tok("kw", w, ln, col, sp))
                else:
                    out.append(Tok("id", w, ln, col, sp))
                i = j
            elif c == '"':
                i = self._string(s, i, ln, col0, out, sp)
            elif c == "'":
                i = self._char(s, i, ln, col0, out, sp)
            else:
                for op in OPS3 + OPS2:
                    if s.startswith(op, i):
                        out.append(Tok("op", op, ln, col, sp))
                        i += len(op)
                        break
                else:
                    if c in OPS1:
                        out.append(Tok("op", c, ln, col, sp))
                        i += 1
                    else:
                        raise self.error("S1", ln, col, f"bad char {c!r}")
            sp = False

    def _number(self, s, i, ln, col0, out, sp):
        n, j, col = len(s), i, col0 + i
        while j < n and s[j].isdigit():
            j += 1
        real = False
        if j + 1 < n and s[j] == "." and s[j + 1].isdigit():
            real = True
            j += 1
            while j < n and s[j].isdigit():
                j += 1
        if j < n and s[j] in "eE" and (s[j + 1:j + 2].isdigit() or (s[j + 1:j + 2] in "+-" and s[j + 2:j + 3].isdigit())):
            real = True
            j += 2
            while j < n and s[j].isdigit():
                j += 1
        txt = s[i:j]
        if real:
            out.append(Tok("real", float(txt), ln, col, sp))
            return j
        suffix = ""
        if j < n and s[j] == "u":
            suffix = "u"
            j += 1
        if j < n and (s[j].isalnum() or s[j] == "_"):
            raise self.error("S6", ln, col, "bad number")
        out.append(Tok("int", (int(txt), suffix), ln, col, sp))
        return j

    def _escape(self, s, i, ln, col0):
        """s[i] == backslash; return (byte value, next index)."""
        if i + 1 >= len(s):
            raise self.error("S5", ln, col0 + i, "bad escape")
        e = s[i + 1]
        if e == "x":
            h = s[i + 2:i + 4]
            try:
                return int(h, 16), i + 4
            except ValueError:
                raise self.error("S5", ln, col0 + i, "bad escape \\x")
        if e in ESC:
            return ESC[e], i + 2
        raise self.error("S5", ln, col0 + i, f"bad escape \\{e}")

    def _char(self, s, i, ln, col0, out, sp):
        col = col0 + i
        j = i + 1
        if j >= len(s):
            raise self.error("S2", ln, col, "unterminated char")
        if s[j] == "\\":
            v, j = self._escape(s, j, ln, col0)
        else:
            enc = s[j].encode()
            if len(enc) != 1:
                raise self.error("S2", ln, col, "char literal must be one byte")
            v, j = enc[0], j + 1
        if s[j:j + 1] != "'":
            raise self.error("S2", ln, col, "unterminated char")
        out.append(Tok("char", v, ln, col, sp))
        return j + 1

    def _string(self, s, i, ln, col0, out, sp):
        col = col0 + i
        n, j = len(s), i + 1
        parts, buf = [], bytearray()
        while True:
            if j >= n:
                raise self.error("S2", ln, col, "unterminated string")
            c = s[j]
            if c == '"':
                j += 1
                break
            if c == "\\":
                v, j = self._escape(s, j, ln, col0)
                buf.append(v)
            elif c == "{":
                if buf:
                    parts.append(bytes(buf))
                    buf = bytearray()
                k, depth = j + 1, 0
                while k < n:
                    ch = s[k]
                    if ch in "\"'":
                        k = _skip_str(s, k + 1, ch)
                        if k < 0:
                            raise self.error("S2", ln, col0 + j, "unterminated interpolation")
                        continue
                    if ch in "([":
                        depth += 1
                    elif ch in ")]":
                        depth -= 1
                    elif ch == "}" and depth <= 0:
                        break
                    k += 1
                if k >= n:
                    raise self.error("S2", ln, col0 + j, "unterminated interpolation")
                inner = s[j + 1:k]
                fmt, d, q = None, 0, 0
                while q < len(inner):
                    ch = inner[q]
                    if ch in "\"'":
                        q = _skip_str(inner, q + 1, ch)
                        continue
                    if ch in "([":
                        d += 1
                    elif ch in ")]":
                        d -= 1
                    elif ch == ":" and d == 0:
                        fmt, inner = inner[q + 1:], inner[:q]
                        break
                    q += 1
                parts.append(Interp(inner, fmt, ln, col0 + j + 1))
                j = k + 1
            else:
                buf += c.encode()
                j += 1
        if buf or not parts:
            parts.append(bytes(buf))
        out.append(Tok("str", parts, ln, col, sp))
        return j


def lex(text, **kw):
    return Lexer(text, **kw).tokens()
