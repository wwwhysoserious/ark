"""Recursive-descent parser (grammar: spec/grammar.ebnf) with minimal statement-level error recovery."""
from . import nodes as A
from .errors import CompileError, err
from .lexer import lex, Lexer, TYPE_KW, Interp

ASSIGN_OPS = ("=", "+=", "-=", "*=", "/=", "%=", "|=", "&=", "^=", "or=")
STARTS_ARG_KW = ("true", "false", "nil", "not", "new", "match")


class Parser:
    def __init__(self, toks, typenames=None, errors=None, sigfile=False):
        self.sigfile = sigfile
        self.toks, self.p = toks, 0
        self.errors = errors if errors is not None else []
        self.in_index = 0
        self.seq = 0
        self.typenames = set(typenames or ())
        for i, t in enumerate(toks):
            if t.kind == "kw" and t.val == "type" and i + 1 < len(toks) and toks[i + 1].kind == "id":
                self.typenames.add(toks[i + 1].val)

    # ---- token helpers
    def peek(self, k=0):
        i = self.p + k
        return self.toks[i] if i < len(self.toks) else self.toks[-1]

    def next(self):
        t = self.toks[self.p]
        if t.kind != "eof":
            self.p += 1
        return t

    def is_op(self, v, k=0):
        t = self.peek(k)
        return t.kind == "op" and t.val == v

    def is_kw(self, v, k=0):
        t = self.peek(k)
        return t.kind == "kw" and t.val == v

    def accept_op(self, v):
        if self.is_op(v):
            return self.next()

    def accept_kw(self, v):
        if self.is_kw(v):
            return self.next()

    def desc(self, t):
        if t.kind in ("nl", "indent", "dedent", "eof"):
            return {"nl": "end of line", "indent": "indent", "dedent": "dedent", "eof": "end of file"}[t.kind]
        if t.kind == "str":
            return "string"
        v = t.val[0] if t.kind == "int" else t.val
        return f"'{v}'"

    def fail(self, want, t=None):
        t = t or self.peek()
        return CompileError("S4", t.line, t.col, f"want {want} got {self.desc(t)}")

    def expect_op(self, v):
        if not self.is_op(v):
            raise self.fail(f"'{v}'")
        return self.next()

    def expect_kw(self, v):
        if not self.is_kw(v):
            raise self.fail(f"'{v}'")
        return self.next()

    def expect_id(self):
        t = self.peek()
        if t.kind != "id":
            raise self.fail("name")
        return self.next()

    def end_stmt(self):
        t = self.peek()
        if t.kind == "nl":
            self.next()
        elif t.kind in ("dedent", "eof"):
            pass
        elif self.p > 0 and self.toks[self.p - 1].kind == "dedent":
            pass
        else:
            raise self.fail("end of line")

    def at_line_end(self):
        return self.peek().kind in ("nl", "dedent", "eof")

    def sync(self):
        depth = 0
        while True:
            t = self.peek()
            if t.kind == "eof":
                return
            if t.kind == "indent":
                depth += 1
            elif t.kind == "dedent":
                if depth == 0:
                    return
                depth -= 1
            elif t.kind == "nl" and depth == 0:
                self.next()
                if self.peek().kind == "indent":
                    d = 0
                    while True:
                        u = self.next()
                        if u.kind == "indent":
                            d += 1
                        elif u.kind == "dedent":
                            d -= 1
                            if d == 0:
                                break
                        elif u.kind == "eof":
                            break
                return
            self.next()

    # ---- program
    def parse_program(self):
        prog = A.Program(1, 1)
        while self.peek().kind != "eof":
            if self.peek().kind == "nl":
                self.next()
                continue
            if self.peek().kind in ("indent", "dedent"):
                t = self.next()
                self.errors.append(CompileError("S3", t.line, t.col, "unexpected indent"))
                continue
            try:
                self.top_item(prog)
            except CompileError as e:
                self.errors.append(e)
                self.sync()
        return prog

    def top_item(self, prog):
        t = self.peek()
        self.seq += 1
        if t.kind == "kw" and t.val in ("fn", "type", "use", "extern"):
            f = {"fn": self.parse_fn, "type": self.parse_typedef, "use": self.parse_use, "extern": self.parse_extern}[t.val]
            it = f()
            it.order = self.seq
            prog.items.append(it)
        else:
            s = self.parse_stmt()
            s.order = self.seq
            prog.stmts.append(s)

    # ---- items
    def parse_use(self):
        t = self.next()
        seg = self.peek()
        if seg.kind == "id" or (seg.kind == "kw" and seg.val in TYPE_KW):
            path = [self.next().val]
        else:
            path = [self.expect_id().val]
        while self.accept_op("/") or self.accept_op("."):
            seg = self.peek()
            if seg.kind == "id" or (seg.kind == "kw" and seg.val in TYPE_KW):
                path.append(self.next().val)
            else:
                path.append(self.expect_id().val)
        self.end_stmt()
        return A.Use(t.line, t.col, path)

    def parse_extern(self):
        t = self.next()
        s = self.peek()
        if s.kind != "str":
            raise self.fail("string")
        self.next()
        abi = b"".join(p for p in s.val if isinstance(p, bytes)).decode()
        libs = []
        while self.peek().kind == "str":
            libs.append(b"".join(p for p in self.next().val if isinstance(p, bytes)).decode())
        if self.peek().kind != "nl":
            raise self.fail("end of line")
        self.next()
        sigs = []
        if self.peek().kind == "indent":
            self.next()
            while self.peek().kind not in ("dedent", "eof"):
                if self.peek().kind == "nl":
                    self.next()
                    continue
                try:
                    f = self.parse_fn(sig=True)
                    sigs.append(f)
                except CompileError as e:
                    self.errors.append(e)
                    self.sync()
            if self.peek().kind == "dedent":
                self.next()
        return A.Extern(t.line, t.col, abi, libs, sigs)

    def parse_typedef(self):
        t = self.next()
        name = self.expect_id()
        td = A.TypeDef(t.line, t.col, name.val)
        if self.accept_op("="):
            td.variants = []
            while True:
                v = self.expect_id()
                tyn = None
                if not self.is_op("|") and not self.at_line_end():
                    tyn = self.parse_type()
                td.variants.append((v.val, tyn, v.line, v.col))
                if not self.accept_op("|"):
                    break
            self.end_stmt()
            return td
        self.end_stmt()
        if self.peek().kind == "indent":
            self.next()
            while self.peek().kind not in ("dedent", "eof"):
                if self.peek().kind == "nl":
                    self.next()
                    continue
                try:
                    names = [self.expect_id()]
                    while self.accept_op(","):
                        names.append(self.expect_id())
                    tyn = self.parse_type()
                    default = self.parse_expr() if self.accept_op("=") else None
                    self.end_stmt()
                    for n in names:
                        td.fields.append((n.val, tyn, default, n.line, n.col))
                except CompileError as e:
                    self.errors.append(e)
                    self.sync()
            if self.peek().kind == "dedent":
                self.next()
        return td

    def parse_type(self):
        t = self.peek()
        if t.kind == "kw" and t.val in TYPE_KW:
            self.next()
            return A.TyName(t.line, t.col, t.val)
        if t.kind == "kw" and t.val == "map":
            self.next()
            self.expect_op("[")
            kt = self.parse_type()
            self.expect_op("]")
            vt = self.parse_type()
            return A.TyMap(t.line, t.col, kt, vt)
        if t.kind == "id":
            self.next()
            if self.is_op(".") and not self.peek().sp and self.peek(1).kind == "id":
                self.next()
                t2 = self.next()
                return A.TyName(t.line, t.col, f"{t.val}.{t2.val}")
            return A.TyName(t.line, t.col, t.val)
        if self.is_op("*"):
            self.next()
            return A.TyPtr(t.line, t.col, self.parse_type())
        if self.is_op("["):
            self.next()
            if self.accept_op("]"):
                return A.TySlice(t.line, t.col, self.parse_type())
            n = self.parse_expr()
            self.expect_op("]")
            return A.TyArr(t.line, t.col, n, self.parse_type())
        raise self.fail("type")

    def at_type_start(self):
        t = self.peek()
        return (t.kind == "kw" and (t.val in TYPE_KW or t.val == "map")) or t.kind == "id" or self.is_op("[") or self.is_op("*")

    def parse_fn(self, sig=False):
        t = self.next()
        name = self.next() if (self.sigfile and self.peek().kind == "kw" and self.peek().val in TYPE_KW) else self.expect_id()
        fn = A.FnDef(t.line, t.col, name.val)
        fn.line, fn.col = name.line, name.col
        if self.is_op("(") and not self.peek().sp:
            self.next()
            if not self.is_op(")"):
                while True:
                    fn.params.append(self.parse_param())
                    if not self.accept_op(","):
                        break
            self.expect_op(")")
            if not self.at_line_end() and not self.is_op("=") and not self.is_op("!"):
                fn.rtyn = self.parse_type()
            if self.accept_op("!"):
                fn.bang = True
            if sig or (self.at_line_end() and not self.block_follows()):
                if not sig and not self.sigfile:
                    raise self.fail("body")
                self.end_stmt()
                return fn
        else:
            while self.peek().kind == "id":
                fn.params.append(self.parse_param(bare=True))
                if not self.accept_op(","):
                    break
            if sig:
                self.end_stmt()
                return fn
            if self.at_line_end() and not self.block_follows():
                if not self.sigfile:
                    raise self.fail("body")
                self.end_stmt()  # signature-only declaration (core/*/*.ak)
                return fn
        if self.is_op("="):
            # one-liner body, or (bare form) the default of the last param when a block follows
            self.next()
            e = self.parse_expr()
            if self.peek().kind == "nl" and self.peek(1).kind == "indent" and fn.params and fn.params[-1].default is None and self.toks[self.p - 1].kind != "dedent":
                fn.params[-1].default = e
                if self.is_op(","):
                    pass
                fn.body = self.parse_block()
                return fn
            self.end_stmt()
            r = A.Ret(e.line, e.col, [e])
            fn.body = [r]
            return fn
        fn.body = self.parse_block()
        return fn

    def block_follows(self):
        return self.peek().kind == "nl" and self.peek(1).kind == "indent"

    def parse_param(self, bare=False):
        n = self.expect_id()
        p = A.Param(n.line, n.col, n.val)
        t = self.peek()
        is_qtype = (
            t.kind == "id" and self.is_op(".", 1) and not self.peek(1).sp
            and self.peek(2).kind == "id" and f"{t.val}.{self.peek(2).val}" in self.typenames
        )
        if (t.kind == "kw" and (t.val in TYPE_KW or t.val == "map")) or (t.kind == "id" and t.val in self.typenames) or is_qtype or (self.is_op("[") and t.sp) or self.is_op("*"):
            p.tyn = self.parse_type()
        if bare and self.is_op("=") and self.default_ahead():
            self.next()
            p.default = self.parse_expr()
        elif not bare and self.accept_op("="):
            p.default = self.parse_expr()
        return p

    def default_ahead(self):
        """In bare `fn f a, b = 1` form: is `= expr` a default (followed by `,` or a block) rather than a one-liner body?"""
        k, depth = 1, 0
        while True:
            t = self.peek(k)
            if t.kind in ("eof", "dedent"):
                return False
            if t.kind == "op" and t.val in "([":
                depth += 1
            elif t.kind == "op" and t.val in ")]":
                depth -= 1
            elif depth == 0 and t.kind == "op" and t.val == ",":
                return True
            elif t.kind == "nl":
                return self.peek(k + 1).kind == "indent"
            k += 1

    # ---- statements
    def parse_block(self):
        if self.peek().kind != "nl":
            raise self.fail("end of line")
        self.next()
        if self.peek().kind != "indent":
            raise self.fail("indented block")
        self.next()
        body = []
        while self.peek().kind not in ("dedent", "eof"):
            if self.peek().kind == "nl":
                self.next()
                continue
            try:
                body.append(self.parse_stmt())
            except CompileError as e:
                self.errors.append(e)
                self.sync()
        if self.peek().kind == "dedent":
            self.next()
        return body

    def parse_body(self):
        """Block, or ONE simple statement on the same line as the header."""
        if self.peek().kind == "nl":
            return self.parse_block()
        s = self.parse_simple()
        self.end_stmt()
        return [s]

    def parse_cond(self):
        e = self.parse_expr()
        if self.is_op("=") and isinstance(e, (A.Name, A.Field, A.Index)):
            t = self.next()
            v = self.parse_expr()
            return A.AssignE(t.line, t.col, e, v)
        return e

    def parse_stmt(self):
        t = self.peek()
        if t.kind == "kw":
            v = t.val
            if v == "if":
                return self.parse_if()
            if v == "while":
                self.next()
                c = self.parse_cond()
                return A.While(t.line, t.col, c, self.parse_body())
            if v == "for":
                return self.parse_for()
            if v == "scope":
                self.next()
                name = self.next().val if self.peek().kind == "id" else None
                return A.ScopeS(t.line, t.col, name, self.parse_block())
            if v == "finally":
                self.next()
                s = self.parse_simple()
                self.end_stmt()
                return A.Finally(t.line, t.col, s)
            if v == "match":
                m = self.parse_match(False)
                return A.MatchS(t.line, t.col, m)
            if v in ("fn", "type", "use", "extern"):
                raise CompileError("S4", t.line, t.col, f"'{v}' only at top level")
            if v in ("elif", "else"):
                raise CompileError("S4", t.line, t.col, f"'{v}' without if")
        s = self.parse_simple()
        self.end_stmt()
        return s

    def parse_if(self):
        t = self.next()
        n = A.If(t.line, t.col)
        n.conds.append(self.parse_cond())
        n.bodies.append(self.parse_body())
        while True:
            if self.is_kw("elif"):
                self.next()
                n.conds.append(self.parse_cond())
                n.bodies.append(self.parse_body())
            elif self.is_kw("else") and not (self.peek(1).kind == "op" and self.peek(1).val == ":"):
                self.next()
                n.els = self.parse_body()
                break
            else:
                break
        return n

    def parse_for(self):
        t = self.next()
        n = A.For(t.line, t.col)
        if self.peek().kind != "nl":
            while True:
                v = self.expect_id()
                n.vars.append((v.val, v.line, v.col))
                if not self.accept_op(","):
                    break
            self.expect_kw("in")
            e = self.parse_expr()
            if self.is_op(".."):
                r = self.next()
                e = A.Range(r.line, r.col, e, self.parse_or())
            n.it = e
        n.body = self.parse_body()
        return n

    def parse_match(self, is_expr):
        t = self.next()
        m = A.MatchE(t.line, t.col, is_expr=is_expr)
        m.subject = self.parse_expr()
        if self.peek().kind != "nl":
            raise self.fail("end of line")
        self.next()
        if self.peek().kind != "indent":
            raise self.fail("indented match arms")
        self.next()
        while self.peek().kind not in ("dedent", "eof"):
            if self.peek().kind == "nl":
                self.next()
                continue
            try:
                a = self.peek()
                if self.is_kw("else") and self.is_op(":", 1):
                    self.next(); self.next()
                    body = self.parse_simple()
                    self.end_stmt()
                    m.els = body
                    continue
                if a.kind == "id" and self.is_op(".", 1) and not self.peek(1).sp and self.peek(2).kind == "id" and self.peek(3).kind == "id" and self.is_op(":", 4):
                    m_tok = self.next(); self.next(); v = self.next(); b = self.next()
                    pat = (f"{m_tok.val}.{v.val}", b.val, m_tok.line, m_tok.col, b.line, b.col)
                elif a.kind == "id" and self.peek(1).kind == "id" and self.is_op(":", 2):
                    v, b = self.next(), self.next()
                    pat = (v.val, b.val, v.line, v.col, b.line, b.col)
                else:
                    pat = self.parse_expr()
                self.expect_op(":")
                body = self.parse_simple()
                self.end_stmt()
                m.arms.append(A.Arm(a.line, a.col, pat, body))
            except CompileError as e:
                self.errors.append(e)
                self.sync()
        if self.peek().kind == "dedent":
            self.next()
        return m

    def starts_arg(self, t):
        if not t.sp:
            return False
        if t.kind in ("int", "real", "str", "char", "id"):
            return True
        if t.kind == "kw":
            return t.val in STARTS_ARG_KW or t.val in TYPE_KW
        return t.kind == "op" and t.val in ("[", "(")

    def parse_simple(self):
        t = self.peek()
        if t.kind == "kw":
            if t.val == "ret":
                self.next()
                vals = []
                if not self.at_line_end() and not self.is_kw("else"):
                    vals = [self.parse_expr()]
                    while self.accept_op(","):
                        vals.append(self.parse_expr())
                return A.Ret(t.line, t.col, vals)
            if t.val == "err":
                self.next()
                v = None if (self.at_line_end() or self.is_kw("else")) else self.parse_expr()
                return A.ErrS(t.line, t.col, v)
            if t.val == "break":
                self.next()
                return A.Break(t.line, t.col)
            if t.val == "continue":
                self.next()
                return A.Continue(t.line, t.col)
        if t.kind == "id":
            d = self.try_decl()
            if d:
                return d
            n1 = self.peek(1)
            if self.starts_arg(n1) and not (n1.kind == "op" and n1.val == "[" and self.looks_like_index_after_space()):
                self.next()
                args = [self.parse_expr()]
                while self.accept_op(","):
                    args.append(self.parse_expr())
                c = A.Call(t.line, t.col, A.Name(t.line, t.col, t.val), args)
                return self.finish_expr_stmt(c)
        e = self.parse_expr()
        if isinstance(e, A.ElseBlock):
            return e
        targets = [e]
        while self.is_op(","):
            self.next()
            targets.append(self.parse_expr())
        o = self.peek()
        if o.kind == "op" and o.val in ASSIGN_OPS:
            self.next()
            vals = [self.parse_expr()]
            while self.accept_op(","):
                vals.append(self.parse_expr())
            for x in targets:
                if not isinstance(x, (A.Name, A.Field, A.Index, A.Unary, A.Call)):
                    raise err("S4", x, "bad assignment target")
            return A.Assign(o.line, o.col, targets, o.val, vals)
        if len(targets) > 1:
            raise self.fail("'='")
        if o.kind == "op" and o.val in ("++", "--"):
            self.next()
            return A.IncDec(o.line, o.col, e, o.val)
        return A.ExprS(e.line, e.col, e)

    def finish_expr_stmt(self, c):
        return A.ExprS(c.line, c.col, c)

    def looks_like_index_after_space(self):
        return False

    def try_decl(self):
        """`a, b int`, `buf [4096]byte`, `root *Node`, `x Node`, optional `= init` (single name)."""
        k, names = 0, []
        while True:
            t = self.peek(k)
            if t.kind != "id":
                return None
            names.append(t)
            k += 1
            if self.is_op(",", k):
                k += 1
                continue
            break
        t = self.peek(k)
        ok = False
        if t.kind == "kw" and (t.val in TYPE_KW or t.val == "map"):
            ok = True
        elif t.kind == "id" and t.val in self.typenames and (self.peek(k + 1).kind in ("nl", "eof", "dedent") or self.is_op("=", k + 1)):
            ok = True
        elif (
            t.kind == "id" and self.is_op(".", k + 1) and not self.peek(k + 1).sp
            and self.peek(k + 2).kind == "id" and f"{t.val}.{self.peek(k + 2).val}" in self.typenames
            and (self.peek(k + 3).kind in ("nl", "eof", "dedent") or self.is_op("=", k + 3))
        ):
            ok = True
        elif t.kind == "op" and t.val == "[" and t.sp:
            ok = True
        elif t.kind == "op" and t.val == "*" and t.sp and self.peek(k + 1).kind in ("id", "kw") and not self.peek(k + 1).sp:
            ok = True
        if not ok:
            return None
        self.p += k
        tyn = self.parse_type()
        init = None
        if len(names) == 1 and self.accept_op("="):
            init = self.parse_expr()
        return A.DeclZero(names[0].line, names[0].col, [(n.val, n.line, n.col) for n in names], tyn, init)

    # ---- expressions
    def parse_exprs(self):
        out = [self.parse_expr()]
        while self.accept_op(","):
            out.append(self.parse_expr())
        return out

    def parse_expr(self):
        e = self.parse_tern()
        while self.is_kw("else"):
            t = self.next()
            n = self.peek()
            if n.kind == "nl":
                if self.peek(1).kind != "indent":
                    raise self.fail("block")
                return A.ElseBlock(t.line, t.col, e, self.parse_block())
            if n.kind == "kw" and n.val in ("ret", "break", "continue", "err"):
                alt = self.parse_simple()
            else:
                alt = self.parse_tern()
            e = A.Else(t.line, t.col, e, alt)
        return e

    def parse_tern(self):
        e = self.parse_or()
        if self.is_kw("if"):
            t = self.next()
            c = self.parse_or()
            self.expect_kw("else")
            b = self.parse_tern()
            return A.Ternary(t.line, t.col, c, e, b)
        return e

    def parse_or(self):
        e = self.parse_and()
        while self.is_kw("or"):
            t = self.next()
            e = A.Bin(t.line, t.col, "or", e, self.parse_and())
        return e

    def parse_and(self):
        e = self.parse_not()
        while self.is_kw("and"):
            t = self.next()
            e = A.Bin(t.line, t.col, "and", e, self.parse_not())
        return e

    def parse_not(self):
        if self.is_kw("not"):
            t = self.next()
            return A.Not(t.line, t.col, self.parse_not())
        return self.parse_cmp()

    def parse_cmp(self):
        e = self.parse_bin(0)
        t = self.peek()
        if t.kind == "op" and t.val in ("==", "!=", "<", "<=", ">", ">="):
            self.next()
            return A.Bin(t.line, t.col, t.val, e, self.parse_bin(0))
        if t.kind == "kw" and t.val == "in":
            self.next()
            r = self.parse_bin(0)
            if self.is_op(".."):
                d = self.next()
                r = A.Range(d.line, d.col, r, self.parse_bin(0))
            return A.Bin(t.line, t.col, "in", e, r)
        return e

    LEVELS = [("|",), ("^",), ("&",), ("<<", ">>"), ("+", "-"), ("*", "/", "%")]

    def parse_bin(self, lvl):
        if lvl == len(self.LEVELS):
            return self.parse_unary()
        e = self.parse_bin(lvl + 1)
        while True:
            t = self.peek()
            if t.kind == "op" and t.val in self.LEVELS[lvl]:
                self.next()
                e = A.Bin(t.line, t.col, t.val, e, self.parse_bin(lvl + 1))
            else:
                return e

    def parse_unary(self):
        t = self.peek()
        if t.kind == "op" and t.val in ("-", "&", "*"):
            self.next()
            return A.Unary(t.line, t.col, t.val, self.parse_unary())
        return self.parse_postfix()

    def parse_postfix(self):
        e = self.parse_primary()
        while True:
            t = self.peek()
            if t.kind != "op":
                return e
            if t.val == "(" and not t.sp:
                self.next()
                args = [] if self.is_op(")") else self.parse_exprs()
                self.expect_op(")")
                e = A.Call(e.line, e.col, e, args)
            elif t.val == "[" and not t.sp:
                self.next()
                self.in_index += 1
                lo = None if self.is_op("..") else self.parse_expr()
                if self.is_op(".."):
                    self.next()
                    hi = None if self.is_op("]") else self.parse_expr()
                    e = A.Slice(t.line, t.col, e, lo, hi)
                else:
                    e = A.Index(t.line, t.col, e, lo)
                self.in_index -= 1
                self.expect_op("]")
            elif t.val == ".":
                self.next()
                n = self.peek()
                if n.kind not in ("id", "kw"):
                    raise self.fail("field name")
                self.next()
                args = None
                if self.is_op("(") and not self.peek().sp:
                    self.next()
                    args = [] if self.is_op(")") else self.parse_exprs()
                    self.expect_op(")")
                e = A.Field(n.line, n.col, e, n.val, args)
            elif t.val == "?":
                self.next()
                e = A.Try(t.line, t.col, e)
            elif t.val in ("++", "--") and self.in_index:
                self.next()
                e = A.PostInc(t.line, t.col, e, t.val)
            else:
                return e

    def parse_primary(self):
        t = self.peek()
        k = t.kind
        if k == "int":
            self.next()
            return A.Num(t.line, t.col, t.val[0], t.val[1])
        if k == "real":
            self.next()
            return A.Real(t.line, t.col, t.val)
        if k == "char":
            self.next()
            return A.Char(t.line, t.col, t.val)
        if k == "str":
            self.next()
            return self.string_node(t)
        if k == "id":
            self.next()
            n = self.peek()
            if n.kind == "op" and n.val == "{" and not n.sp:
                return self.struct_lit(t)
            if n.kind == "op" and n.val == "." and not n.sp and self.peek(1).kind == "id" and self.is_op("{", 2) and not self.peek(2).sp:
                self.next()  # .
                t2 = self.next()
                qtok = type(t)("id", f"{t.val}.{t2.val}", t.line, t.col)
                return self.struct_lit(qtok)
            return A.Name(t.line, t.col, t.val)
        if k == "kw":
            v = t.val
            if v in ("true", "false"):
                self.next()
                return A.Bool(t.line, t.col, v == "true")
            if v == "nil":
                self.next()
                return A.Nil(t.line, t.col)
            if v == "new":
                return self.parse_new()
            if v == "match":
                return self.parse_match(True)
            if v == "map":
                tyn = self.parse_type()
                self.expect_op("{")
                pairs = []
                if not self.is_op("}"):
                    while True:
                        ke = self.parse_expr()
                        self.expect_op(":")
                        ve = self.parse_expr()
                        pairs.append((ke, ve))
                        if not self.accept_op(","):
                            break
                self.expect_op("}")
                return A.MapLit(t.line, t.col, tyn, pairs)
            if v in TYPE_KW:
                self.next()
                return A.Name(t.line, t.col, v)
        if k == "op":
            if t.val == "(":
                self.next()
                e = self.parse_expr()
                self.expect_op(")")
                return e
            if t.val == "[":
                self.next()
                if self.is_op("]"):
                    raise CompileError("S4", t.line, t.col, "empty array literal")
                first = self.parse_expr()
                if self.is_kw("for"):
                    self.next()
                    vs = []
                    while True:
                        v = self.expect_id()
                        vs.append((v.val, v.line, v.col))
                        if not self.accept_op(","):
                            break
                    self.expect_kw("in")
                    it = self.parse_expr()
                    if self.is_op(".."):
                        r = self.next()
                        it = A.Range(r.line, r.col, it, self.parse_or())
                    self.expect_op("]")
                    return A.Comp(t.line, t.col, first, vs, it)
                items = [first]
                while self.accept_op(","):
                    items.append(self.parse_expr())
                self.expect_op("]")
                return A.ArrayLit(t.line, t.col, items)
        raise self.fail("expression")

    def struct_lit(self, t):
        self.next()  # {
        inits = []
        if not self.is_op("}"):
            while True:
                n = self.expect_id()
                self.expect_op(":")
                inits.append((n.val, self.parse_expr(), n.line, n.col))
                if not self.accept_op(","):
                    break
        self.expect_op("}")
        return A.StructLit(t.line, t.col, t.val, inits)

    def parse_new(self):
        t = self.next()
        count = None
        if self.is_op("["):
            self.next()
            count = self.parse_expr()
            self.expect_op("]")
        tyn = self.parse_type()
        arena = None
        if self.is_kw("in"):
            self.next()
            arena = self.expect_id().val
        return A.New(t.line, t.col, count, tyn, arena)

    def string_node(self, t):
        parts = []
        for p in t.val:
            if isinstance(p, bytes):
                parts.append(p)
            else:
                toks = Lexer(p.src, p.line, p.col, inline=True).tokens()
                sub = Parser(toks, self.typenames, self.errors)
                e = sub.parse_expr()
                if sub.peek().kind not in ("nl", "eof"):
                    raise sub.fail("end of interpolation")
                parts.append((e, p.fmt))
        return A.Str(t.line, t.col, parts)


def parse(text, path="", extra_types=None, sigfile=False):
    errors = []
    toks = lex(text)
    p = Parser(toks, extra_types, errors, sigfile)
    prog = p.parse_program()
    prog.path = path
    if errors:
        errors.sort(key=lambda e: (e.line, e.col))
        raise MultiError(errors)
    return prog


class MultiError(Exception):
    def __init__(self, errors):
        self.errors = errors
        super().__init__(str(errors[0]))
