"""Checker: strict local inference, per-call-site monomorphisation, error values, match/sum types,
static bounds on constants and the arena escape rule. Annotates a per-instance copy of the AST for codegen."""
import copy
from dataclasses import fields, is_dataclass
from . import nodes as A
from . import tys as T
from . import core
from .errors import CompileError, err
from .tys import *  # noqa

ARITH = ("+", "-", "*", "/", "%")
BITS = ("|", "&", "^", "<<", ">>")
CMP = ("==", "!=", "<", "<=", ">", ">=")
C_RESERVED = set("auto break case char const continue default do double else enum extern float for goto if inline int long register restrict return short signed sizeof static struct switch typedef union unsigned void volatile while bool true false main errno stdin stdout stderr NULL EOF".split())
INTRINSICS = ("print", "swap", "int", "real", "str", "sorted", "len", "push", "sort")
MAP_KEY_TYPES = (STR, BYTES, INT, LONG, UINT, ULONG, BYTE, BOOL)


def rank(depth):
    return 2 * depth


def walk(n):
    """All AST nodes below n (pre-order)."""
    stack = [n]
    while stack:
        x = stack.pop()
        if isinstance(x, (list, tuple)):
            stack.extend(x)
        elif is_dataclass(x) and not isinstance(x, type):
            yield x
            for f in fields(x):
                if f.name in ("sym", "syms", "target", "decl", "call", "ar_sym", "variant", "idx_sym"):
                    continue
                v = getattr(x, f.name, None)
                if isinstance(v, (list, tuple)) or is_dataclass(v):
                    stack.append(v)


class Sym:
    def __init__(self, name, ty, kind, depth=1, lv=-1, order=0):
        self.name, self.ty, self.kind, self.depth, self.lv, self.order = name, ty, kind, depth, lv, order
        self.cname = name
        self.alias = False
        self.param_index = None
        self.bound = None  # slice sym this loop index is bounded by
        self.used = False
        self.assigned = False

    def __repr__(self):
        return f"Sym({self.name}:{self.ty})"


class Scope:
    def __init__(self, parent, depth):
        self.parent, self.vars, self.depth = parent, {}, depth


class Inst:
    def __init__(self, fn, key, ptys):
        self.fn, self.key, self.ptys = fn, key, ptys
        self.params, self.body, self.ret, self.fallible = [], [], VOID, False
        self.cname, self.effects, self.defaults = "", set(), []


class StructInfo:
    def __init__(self, td, uid=None, cname=None):
        self.td, self.name, self.fields, self.defaults = td, td.name, {}, {}
        self.uid = uid or td.name
        self.cname = cname or ("ak_" + td.name)
        self.module = td.module


class SumInfo:
    def __init__(self, td, uid=None, cname=None):
        self.td, self.name, self.variants = td, td.name, []  # (name, Ty|None)
        self.uid = uid or td.name
        self.cname = cname or ("ak_" + td.name)
        self.module = td.module


class ExternInfo:
    def __init__(self, fn, ptys, ret, libs):
        self.fn, self.name, self.ptys, self.ret, self.libs = fn, fn.name, ptys, ret, libs


class Ctx:
    def __init__(self, inst, fn, is_main=False, module=None):
        self.inst, self.fn, self.is_main = inst, fn, is_main
        self.scope = None
        self.depth = 1
        self.amb = [1]
        self.ret = None
        self.ret_node = None
        self.fallible = is_main
        self.loops = 0
        self.order = 10 ** 9 if is_main else fn.order
        self.module = module if module is not None else (fn.module if fn else None)


class _SingleModule:
    """Fallback wrapper when check() is called directly with an A.Program (e.g. unit tests)."""
    def __init__(self, prog):
        self.key = "<entry>"
        self.mtag = ""
        self.path = getattr(prog, "path", "<stdin>")
        self.prog = prog
        self.imports = {}
        self.import_list = []
        self.fns = {}
        self.structs = {}
        self.sums = {}
        self.variants = {}
        self.externs = {}


class Checker:
    def __init__(self, prog, no_bounds=False, root_mod=None, all_modules=None):
        if root_mod is None:
            root_mod = _SingleModule(prog)
            for it in prog.items:
                if isinstance(it, (A.FnDef, A.TypeDef)):
                    it.module = root_mod
            all_modules = [root_mod]
        self.root_mod = root_mod
        self.all_modules = all_modules
        self.prog = root_mod.prog
        self.errs = []
        self.builtins, self.core_globals, _ = core.load()
        self.structs, self.sums, self.variants, self.fns, self.externs = {}, {}, {}, {}, {}
        self.rets, self.effects = {}, {}
        self.insts, self.order = {}, []
        self.globals = {}
        self.unk = False
        self.unk_void = False
        self.ctx = None
        self.libs = []
        self.main_body = []
        self.main_ctx = None
        self.pre = {}  # name -> order of first top-level declaration
        self.fall_cache = {}
        self.collect()

    # ---- errors
    def fail(self, code, node, msg):
        raise err(code, node, msg)

    def report(self, e):
        if (e.line, e.col, e.code) not in {(x.line, x.col, x.code) for x in self.errs}:
            self.errs.append(e)

    def _cur_mod(self):
        if self.ctx is not None and self.ctx.module is not None:
            return self.ctx.module
        return self.root_mod

    # ---- collection
    def collect(self):
        # Pass 1: collect all types and fns in each module
        for mod in self.all_modules:
            for it in mod.prog.items:
                if isinstance(it, A.TypeDef):
                    it.module = mod
                    self.add_type(it, mod)
                elif isinstance(it, A.FnDef):
                    it.module = mod
                    if it.body is None:
                        self.report(err("E4", it, f"fn {it.name} has no body"))
                        continue
                    if it.name in mod.fns:
                        self.report(err("E4", it, f"duplicate fn {it.name}"))
                    mod.fns[it.name] = it
        # Keep top-level aliases on root for backwards compatibility
        self.fns = self.root_mod.fns
        self.variants = self.root_mod.variants

        for st in self.prog.stmts:
            names = []
            if isinstance(st, A.Assign):
                names = [t.id for t in st.targets if isinstance(t, A.Name)]
            elif isinstance(st, A.DeclZero):
                names = [n for n, _, _ in st.names]
            for n in names:
                self.pre.setdefault(n, st.order)

        # Pass 2: resolve struct fields, sum variants, and externs in each module
        for mod in self.all_modules:
            for it in mod.prog.items:
                if isinstance(it, A.TypeDef):
                    self.fill_type(it, mod)
            for it in mod.prog.items:
                if isinstance(it, A.Extern):
                    self.add_extern(it, mod)
        self.externs = self.root_mod.externs

    def add_type(self, td, mod=None):
        mod = mod or self.root_mod
        if td.name in mod.structs or td.name in mod.sums or td.name in T.PRIMS:
            self.report(err("E4", td, f"duplicate type {td.name}"))
            return
        uid = td.name if mod.mtag == "" else f"{mod.mtag}.{td.name}"
        cname = f"ak_{td.name}" if mod.mtag == "" else f"akm_{mod.mtag}_{td.name}"
        if td.variants is not None:
            si = SumInfo(td, uid=uid, cname=cname)
            mod.sums[td.name] = si
            self.sums[uid] = si
            for i, (vn, vt, l, c) in enumerate(td.variants):
                if vn in mod.variants:
                    self.report(CompileError("E4", l, c, f"duplicate variant {vn}"))
                mod.variants[vn] = (si, i)
        else:
            st = StructInfo(td, uid=uid, cname=cname)
            mod.structs[td.name] = st
            self.structs[uid] = st

    def fill_type(self, td, mod=None):
        mod = mod or self.root_mod
        try:
            if td.variants is not None:
                si = mod.sums.get(td.name)
                if si and not si.variants:
                    si.variants = [(vn, self.resolve(vt, mod) if vt else None) for vn, vt, l, c in td.variants]
            else:
                st = mod.structs.get(td.name)
                if st and not st.fields:
                    for fname, tyn, default, l, c in td.fields:
                        if fname in st.fields:
                            self.report(CompileError("E4", l, c, f"duplicate field {fname}"))
                        st.fields[fname] = self.resolve(tyn, mod)
                        st.defaults[fname] = default
        except CompileError as e:
            self.report(e)

    def add_extern(self, ex, mod=None):
        mod = mod or self.root_mod
        if ex.abi != "C":
            self.report(err("X1", ex, f'unknown extern abi "{ex.abi}"'))
            return
        for lib in ex.libs:
            if lib not in self.libs:
                self.libs.append(lib)
        for f in ex.sigs:
            try:
                ptys = []
                for p in f.params:
                    if p.tyn is None:
                        self.fail("X1", p, f"extern param {p.name} needs a type")
                    t = self.resolve(p.tyn, mod)
                    if t.k in ("struct", "sum", "array", "map", "slice"):
                        self.fail("X1", p, f"extern param type {t} not supported")
                    ptys.append(t)
                ret = self.resolve(f.rtyn, mod) if f.rtyn else VOID
                if ret.k in ("struct", "sum", "array", "map", "slice"):
                    self.fail("X1", f, f"extern return type {ret} not supported")
                mod.externs[f.name] = ExternInfo(f, ptys, ret, ex.libs)
            except CompileError as e:
                self.report(e)

    # ---- types
    def _lookup_type(self, name, mod, node):
        if "." in name:
            alias, tname = name.split(".", 1)
            imp = mod.imports.get(alias)
            if imp is None:
                self.fail("E1", node, f"undefined module {alias}")
            if tname.startswith("_"):
                self.fail("U3", node, f"{tname} is private in {alias}")
            if tname in imp.structs:
                return struct(imp.structs[tname].uid)
            if tname in imp.sums:
                return sumt(imp.sums[tname].uid)
            self.fail("E1", node, f"undefined type {name}")
        if name in T.PRIMS:
            return T.PRIMS[name]
        if name in mod.structs:
            return struct(mod.structs[name].uid)
        if name in mod.sums:
            return sumt(mod.sums[name].uid)
        if not name.startswith("_"):
            found = []
            seen_keys = set()
            for alias, imp, _ in mod.import_list:
                if imp.key in seen_keys:
                    continue
                seen_keys.add(imp.key)
                if name in imp.structs:
                    found.append((alias, struct(imp.structs[name].uid)))
                elif name in imp.sums:
                    found.append((alias, sumt(imp.sums[name].uid)))
            if len(found) == 1:
                return found[0][1]
            if len(found) > 1:
                self.fail("U3", node, f"ambiguous type {name}, qualify with module name")
        self.fail("E1", node, f"undefined type {name}")

    def resolve(self, tyn, mod=None):
        mod = mod or self._cur_mod()
        if isinstance(tyn, A.TyName):
            return self._lookup_type(tyn.name, mod, tyn)
        if isinstance(tyn, A.TySlice):
            return mk_slice(self.resolve(tyn.elem, mod))
        if isinstance(tyn, A.TyPtr):
            return ptr(self.resolve(tyn.elem, mod))
        if isinstance(tyn, A.TyMap):
            kt = self.resolve(tyn.key, mod)
            vt = self.resolve(tyn.val, mod)
            if kt not in MAP_KEY_TYPES:
                self.fail("E2", tyn.key, f"unsupported map key type {kt}")
            if vt == VOID:
                self.fail("E2", tyn.val, "map value cannot be void")
            return map_ty(kt, vt)
        if isinstance(tyn, A.TyArr):
            n = self.const_int(tyn.n)
            if n is None or n < 0:
                self.fail("E2", tyn, "array size must be a constant")
            return arr(self.resolve(tyn.elem, mod), n)
        self.fail("S4", tyn, "bad type")

    def const_int(self, e):
        if isinstance(e, A.Num):
            return e.val
        if isinstance(e, A.Char):
            return e.val
        if isinstance(e, A.Unary) and e.op == "-":
            v = self.const_int(e.e)
            return -v if v is not None else None
        if isinstance(e, A.Bin) and e.op in ("+", "-", "*"):
            a, b = self.const_int(e.l), self.const_int(e.r)
            if a is not None and b is not None:
                return {"+": a + b, "-": a - b, "*": a * b}[e.op]
        return None

    # ---- driver
    def run(self):
        """Fixpoint over return types, then return (main_body, insts) of the last (stable) round."""
        old = None
        for rnd in range(12):
            self.errs_keep = [e for e in self.errs if getattr(e, "src", None) == "collect"]
            self.round()
            new = {k: (i.ret, i.fallible) for k, i in self.insts.items()}
            if new == self.rets and not self.unk:
                break
            if new == self.rets and self.unk and not self.unk_void:
                self.unk_void = True  # unconstrained results become void
            self.rets = new
        return self.main_body, [self.insts[k] for k in self.order]

    def round(self):
        base = [e for e in self.errs if getattr(e, "phase", "") == "collect"]
        self.errs_collect = list(self.errs) if not hasattr(self, "_c") else self._c
        if not hasattr(self, "_c"):
            self._c = list(self.errs)
        self.errs = list(self._c)
        self.insts, self.order, self.globals = {}, [], {}
        self.unk = False
        self.main_body = copy.deepcopy(self.prog.stmts)
        ctx = Ctx(None, None, True, module=self.root_mod)
        ctx.scope = Scope(None, 1)
        self.ctx = ctx
        self.main_ctx = ctx
        self.check_block_stmts(self.main_body)
        i = 0
        while i < len(self.order):
            self.check_inst(self.insts[self.order[i]])
            i += 1
        self.ctx = None

    # ---- instances
    def syntactic_fallible(self, fn):
        if id(fn) not in self.fall_cache:
            r = fn.bang
            for n in walk(fn.body or []):
                if isinstance(n, (A.Try, A.ErrS)):
                    r = True
                    break
            self.fall_cache[id(fn)] = r
        return self.fall_cache[id(fn)]

    def get_inst(self, fn, ptys):
        mod_key = fn.module.key if fn.module is not None else "<entry>"
        key = (mod_key, fn.name, tuple(ptys))
        inst = self.insts.get(key)
        if inst is None:
            inst = Inst(fn, key, ptys)
            old = self.rets.get(key)
            if fn.rtyn is not None:
                try:
                    inst.ret = self.resolve(fn.rtyn, fn.module or self.root_mod)
                except CompileError as e:
                    self.report(e)
                    inst.ret = UNK
                inst.fallible = fn.bang or self.syntactic_fallible(fn)
            elif old:
                inst.ret, inst.fallible = old
            else:
                inst.ret, inst.fallible = UNK, self.syntactic_fallible(fn)
            if inst.ret == UNK and self.unk_void:
                inst.ret = VOID
            inst.effects = set(self.effects.get(key, ()))
            self.insts[key] = inst
            self.order.append(key)
        return inst

    def check_inst(self, inst):
        fn = inst.fn
        ctx = Ctx(inst, fn, module=fn.module or self.root_mod)
        ctx.scope = Scope(None, 1)
        self.ctx = ctx
        inst.params = []
        for i, (p, t) in enumerate(zip(fn.params, inst.ptys)):
            s = Sym(p.name, t, "param", 1, 0)
            s.param_index = i
            s.cname = p.name if p.name not in C_RESERVED else p.name + "_"
            ctx.scope.vars[p.name] = s
            inst.params.append(s)
        inst.body = copy.deepcopy(fn.body)
        declared = inst.ret if fn.rtyn is not None else None
        ctx.ret = declared
        try:
            self.check_block_stmts(inst.body, tail=True)
        except CompileError as e:
            self.report(e)
        if fn.rtyn is None:
            r = ctx.ret if ctx.ret is not None else VOID
            inst.ret = r
        inst.fallible = inst.fallible or ctx.fallible
        if fn.rtyn is not None and fn.bang:
            inst.fallible = True
        self.effects[inst.key] = set(inst.effects)
        self.ctx = None

    # ---- scopes
    def push(self):
        c = self.ctx
        c.depth += 1
        c.scope = Scope(c.scope, c.depth)

    def pop(self):
        c = self.ctx
        c.scope = c.scope.parent
        c.depth -= 1

    def lookup(self, name):
        c = self.ctx
        s = c.scope
        while s:
            if name in s.vars:
                return s.vars[name]
            s = s.parent
        g = self.globals.get(name)
        if g is not None and c.module is self.root_mod and g.order < c.order:
            return g
        if name in self.core_globals:
            sy = Sym(name, self.core_globals[name], "core", 0, 0)
            sy.cname = "ak_" + name
            return sy
        return None

    def declare(self, name, ty, node, kind="local", lv=-1):
        c = self.ctx
        top_main = c.is_main and c.depth == 1
        if top_main:
            s = Sym(name, ty, "global", 0, lv, getattr(node, "order_", self.cur_order))
            s.cname = "g_" + name
            self.globals[name] = s
            return s
        s = Sym(name, ty, kind, c.depth, lv)
        s.cname = name if name not in C_RESERVED else name + "_"
        c.scope.vars[name] = s
        return s

    cur_order = 0

    def unresolved(self, node, name):
        c = self.ctx
        mod = self._cur_mod()
        if c.is_main and name in self.pre and self.pre[name] >= self.cur_order:
            return err("E15", node, f"{name} used before declaration")
        if name in mod.fns or name in self.builtins or name in mod.externs:
            return err("E5", node, f"{name} is a function, call it")
        if name in mod.structs or name in mod.sums:
            return err("E5", node, f"{name} is a type")
        if name in mod.imports:
            return err("E5", node, f"{name} is a module")
        return err("E1", node, f"undefined {name}")

    # ---- statements
    def check_block_stmts(self, stmts, tail=False, value_ok=True):
        n = len(stmts)
        for i, s in enumerate(stmts):
            if self.ctx.is_main and self.ctx.depth == 1:
                self.cur_order = getattr(s, "order", 0)
            try:
                self.stmt(s, tail and i == n - 1, value_ok)
            except CompileError as e:
                self.report(e)

    def block(self, stmts, tail=False, value_ok=False):
        self.push()
        try:
            self.check_block_stmts(stmts, tail, value_ok)
        finally:
            self.pop()

    def stmt(self, s, tail=False, value_ok=True):
        getattr(self, "s_" + type(s).__name__)(s, tail, value_ok)

    # --- expression helpers
    def val(self, e, hint=None):
        t = self.expr(e, hint)
        if t.k == "res":
            self.fail("E8", e, "unhandled error: use ? or else")
        if t == VOID:
            self.fail("E2", e, "want value got void")
        return t

    def expr(self, e, hint=None):
        t = getattr(self, "x_" + type(e).__name__)(e, hint)
        e.ty = t
        if t == UNK:
            self.unk = True
        if not has_ptr(t):
            e.lv = -1
        return t

    def truthy(self, e):
        t = self.val(e)
        if is_unk(t) or is_num(t) or t == BOOL or t == STR or t.k in ("slice", "ptr", "struct", "array", "map"):
            return t
        self.fail("E10", e, f"{t} has no truth value")

    def conv_ok(self, want, e, t=None):
        t = e.ty if t is None else t
        if not assignable(want, t):
            self.fail("E2", e, f"want {want} got {t}")

    # --- statements
    def s_ExprS(self, s, tail, value_ok):
        e = s.e
        t = self.expr(e)
        if t.k == "res":
            if tail or True:
                if not tail:
                    self.fail("E8", e, "unhandled error: use ? or else")
                # implicit propagation of the tail call
                tr = A.Try(e.line, e.col, e, True)
                tr.ty = t.a
                tr.lv = e.lv
                s.e = tr
                s.tail = True
                self.ctx.fallible = True
                t = t.a
        if tail and value_ok and t not in (VOID,) and not is_unk(t) or (tail and value_ok and t == UNK):
            if not isinstance(e, A.Call) or True:
                s.tail = True
                self.note_ret(t, s.e, s)
        elif tail and not value_ok:
            pass

    def note_ret(self, t, e, node):
        c = self.ctx
        if c.is_main:
            return
        t = decay(t)
        if has_ptr(t) and e.lv > 1:
            self.fail("M1", e, "escape: value does not outlive its scope")
        if c.inst.fn.rtyn is not None:
            self.conv_ok(c.ret, e, t)
            return
        if c.ret is None:
            c.ret = t
        else:
            j = join(c.ret, t)
            if j is None:
                self.fail("E2", e, f"want {c.ret} got {t}")
            c.ret = j

    def s_Ret(self, s, tail, value_ok):
        c = self.ctx
        if c.is_main:
            if s.vals:
                t = self.val(s.vals[0])
                self.conv_ok(INT, s.vals[0])
            return
        if len(s.vals) > 1:
            self.fail("E11", s, "one return value only")
        declared = c.inst.fn.rtyn is not None
        if s.vals:
            e = s.vals[0]
            t = self.val(e, c.ret if declared else None)
            if c.ret == VOID and (declared or c.ret_node is not None and False):
                self.fail("E11", e, "fn returns no value")
            c.ret_node = s
            self.note_ret(t, e, s)
        else:
            if c.ret is not None and c.ret != VOID and not is_unk(c.ret):
                self.fail("E11", s, f"ret needs a value of type {c.ret}")
            if c.ret is None and not declared:
                c.ret = VOID
            c.ret_node = s

    def s_ErrS(self, s, tail, value_ok):
        c = self.ctx
        c.fallible = True
        if s.val is not None:
            t = self.val(s.val)
            if not (is_int(t) or t == STR or is_unk(t)):
                self.fail("E2", s.val, f"want int or str got {t}")

    def s_Break(self, s, tail, value_ok):
        if self.ctx.loops == 0:
            self.fail("E14", s, "break outside loop")

    def s_Continue(self, s, tail, value_ok):
        if self.ctx.loops == 0:
            self.fail("E14", s, "continue outside loop")

    def s_Finally(self, s, tail, value_ok):
        self.stmt(s.stmt, False, False)

    def s_IncDec(self, s, tail, value_ok):
        t = self.val(s.target)
        if is_unk(t):
            return
        self.require_lvalue(s.target)
        if not (is_int(t) or t == REAL or t == STR or t.k == "slice"):
            self.fail("E10", s, f"cannot {s.op} {t}")
        self.mark_assigned(s.target)

    def mark_assigned(self, tg):
        if isinstance(tg, A.Name) and tg.sym is not None:
            tg.sym.assigned = True

    def require_lvalue(self, t):
        if isinstance(t, (A.Name, A.Field, A.Index)):
            if isinstance(t, A.Field) and t.kind not in ("field",):
                self.fail("E13", t, "not assignable")
            return
        if isinstance(t, A.Unary) and t.op == "*":
            return
        if isinstance(t, A.Call) and t.ty is not None and t.ty.k == "struct":
            return
        self.fail("E13", t, "not assignable")

    def s_DeclZero(self, s, tail, value_ok):
        t = self.resolve(s.tyn)
        init_err = None
        if s.init is not None:
            try:
                self.val(s.init, t)
                self.conv_ok(t, s.init)
            except CompileError as e:
                init_err = e
        for name, l, c in s.names:
            if self.lookup_local_only(name):
                self.fail("E4", s, f"{name} already declared")
            if t.k == "array":
                lv = rank(self.ctx.depth)
            elif t.k == "map":
                lv = s.init.lv if (s.init is not None and init_err is None) else self.ctx.amb[-1]
            else:
                lv = s.init.lv if (s.init is not None and init_err is None and has_ptr(t)) else -1
            sy = self.declare(name, t, s, lv=lv)
            s.syms.append(sy)
        if init_err is not None:
            raise init_err

    def lookup_local_only(self, name):
        c = self.ctx
        if c.is_main and c.depth == 1:
            return name in self.globals
        sc = c.scope
        while sc:
            if name in sc.vars:
                return True
            sc = sc.parent
        return False

    def s_Assign(self, s, tail, value_ok):
        nt, nv = len(s.targets), len(s.values)
        if nt != nv:
            self.fail("E3", s, f"want {nt} values got {nv}")
        op = s.op
        types = []
        for i, v in enumerate(s.values):
            hint = None
            tg = s.targets[i]
            if isinstance(tg, A.Name):
                sy = self.lookup(tg.id)
                if sy is not None:
                    hint = sy.ty
            types.append(None)
            try:
                t = self.val(v, hint)
            except CompileError:
                for tg2 in s.targets:
                    if isinstance(tg2, A.Name) and self.lookup(tg2.id) is None:
                        sy2 = self.declare(tg2.id, UNK, tg2)
                        sy2.assigned = True
                raise
            types[i] = t
        s.decl = []
        for tg, v, t in zip(s.targets, s.values, types):
            s.decl.append(None)
            if isinstance(tg, A.Name) and self.lookup(tg.id) is None:
                if op != "=":
                    self.fail("E1", tg, f"undefined {tg.id}")
                if t == NIL:
                    self.fail("E7", v, "cannot infer type of nil")
                dt = decay(t)
                tg.ty = dt
                lv = v.lv if has_ptr(dt) else -1
                if has_ptr(dt) and lv > rank(self.ctx.depth) and not (self.ctx.is_main and self.ctx.depth == 1):
                    self.fail("M1", v, "escape: value does not outlive its scope")
                sy = self.declare(tg.id, dt, tg, lv=lv)
                sy.assigned = True
                tg.sym = sy
                s.decl[-1] = sy
                continue
            tt = self.val(tg)
            if is_unk(tt) and tt == UNK and isinstance(tg, A.Name) and tg.sym is not None and tg.sym.ty == UNK:
                tg.sym.ty = decay(t)  # refine a not-yet-inferred variable
                tt = tg.sym.ty
            self.require_lvalue(tg)
            if op == "=":
                self.conv_ok(tt, v, t)
            elif op == "or=":
                self.conv_ok(tt, v, t)
            else:
                bop = op[:-1]
                if tt == STR and bop == "+":
                    self.conv_ok(STR, v, t)
                elif is_unk(tt) or is_unk(t):
                    pass
                elif is_num(tt) and is_num(t) or (tt == BOOL and bop in "|&^"):
                    if bop in BITS and (tt == REAL or t == REAL):
                        self.fail("E10", s, f"bad operands {tt} {bop} {t}")
                else:
                    self.fail("E10", s, f"bad operands {tt} {bop} {t}")
            self.check_store(tg, v, tt)
            if isinstance(tg, A.Index) and tg.e.ty is not None and tg.e.ty.k == "map" and has_ptr(tg.e.ty.a):
                self.check_store(tg, tg.i, tg.e.ty.a)
            self.mark_assigned(tg)

    def check_store(self, tg, v, tt):
        c = self.ctx
        if not has_ptr(tt) or not has_ptr(v.ty if v.ty else tt):
            return
        Lv = v.lv
        if isinstance(tg, A.Name):
            sy = tg.sym
            if sy is None:
                return
            if sy.kind in ("global", "core"):
                if Lv > 1:
                    self.fail("M1", v, "escape: value does not outlive its scope")
            elif Lv > rank(sy.depth):
                self.fail("M1", v, "escape: value does not outlive its scope")
            sy.lv = max(sy.lv, Lv)
            return
        base = tg.e if isinstance(tg, (A.Field, A.Index)) else (tg.e if isinstance(tg, A.Unary) else tg)
        bl = base.lv if base.lv is not None else 0
        if Lv > max(bl, 1):
            self.fail("M1", v, "escape: value does not outlive its scope")
        if Lv == 1 and bl == 0 and c.inst is not None:
            r = self.root_sym(tg)
            if r is not None and r.kind == "param" and r.param_index is not None:
                c.inst.effects.add(r.param_index)

    def root_sym(self, e):
        while isinstance(e, (A.Field, A.Index, A.Slice, A.Unary, A.Try)):
            e = e.e
        return e.sym if isinstance(e, A.Name) else None

    def s_If(self, s, tail, value_ok):
        for i, (cnd, body) in enumerate(zip(s.conds, s.bodies)):
            self.push()
            try:
                self.cond(cnd)
                self.check_block_stmts(body, tail, False)
            finally:
                self.pop()
        if s.els is not None:
            self.block(s.els, tail, False)

    def cond(self, c):
        if isinstance(c, A.AssignE):
            t = self.val(c.value)
            tg = c.target
            if isinstance(tg, A.Name) and self.lookup(tg.id) is None:
                sy = self.declare(tg.id, decay(t), tg, lv=c.value.lv if has_ptr(t) else -1)
                tg.sym, tg.ty = sy, sy.ty
                c.declared = True
            else:
                tt = self.val(tg)
                self.conv_ok(tt, c.value, t)
                self.mark_assigned(tg)
            if not (is_int(t) or t == BOOL or is_unk(t) or t.k in ("slice", "ptr", "struct", "map") or t == STR):
                self.fail("E10", c, f"{t} has no truth value")
            c.ty = BOOL
            return
        self.truthy(c)

    def s_While(self, s, tail, value_ok):
        self.push()
        self.ctx.loops += 1
        try:
            self.cond(s.cond)
            self.check_block_stmts(s.body, False, False)
        finally:
            self.ctx.loops -= 1
            self.pop()

    def assigns_name(self, body, name):
        for n in walk(body):
            if isinstance(n, A.Assign):
                for t in n.targets:
                    if self.root_name(t) == name:
                        return True
            elif isinstance(n, A.IncDec) and self.root_name(n.target) == name:
                return True
            elif isinstance(n, A.PostInc) and self.root_name(n.e) == name:
                return True
            elif isinstance(n, A.Unary) and n.op == "&" and self.root_name(n.e) == name:
                return True
            elif isinstance(n, A.AssignE) and self.root_name(n.target) == name:
                return True
            elif isinstance(n, A.Call) and isinstance(n.fn, A.Name) and n.fn.id in ("swap", "push", "sort"):
                if any(self.root_name(a) == name for a in n.args):
                    return True
            elif isinstance(n, A.Field) and n.name in ("push", "sort") and self.root_name(n.e) == name:
                return True
        return False

    def root_name(self, e):
        while isinstance(e, (A.Field, A.Index, A.Slice)) and not isinstance(e, A.Name):
            if isinstance(e, A.Field) and e.args is not None:
                return None
            e = e.e
        return e.id if isinstance(e, A.Name) else None

    def iter_elem(self, it, node):
        t = self.val(it) if not isinstance(it, A.Range) else self.expr(it)
        if isinstance(it, A.Range):
            return "range", t.a if t.k == "range" else UNK, t
        if is_int(t):
            return "count", promote(t), t
        if is_unk(t):
            return "slice", UNK, t
        if t.k == "map":
            return "map", t.a, t
        if t == STR or (t.k in ("slice", "array")):
            e = elem_of(t)
            return "slice", e, t
        self.fail("E2", node, f"cannot iterate {t}")

    def s_For(self, s, tail, value_ok):
        self.push()
        self.ctx.loops += 1
        try:
            if s.it is None:
                if s.vars:
                    self.fail("S4", s, "for needs a collection")
                self.check_block_stmts(s.body, False, False)
                return
            mode, et, it_t = self.iter_elem(s.it, s)
            s.mode = mode
            nv = len(s.vars)
            if mode in ("range", "count") and nv != 1:
                self.fail("E3", s, "range loop takes one variable")
            if nv > 2:
                self.fail("E3", s, "at most two loop variables")
            d = self.ctx.depth
            syms = []
            if mode == "map":
                kt, vt = it_t.a, it_t.n
                k_name = s.vars[0][0]
                k_sym = Sym(k_name, kt, "local", d, s.it.lv if has_ptr(kt) else -1)
                k_sym.cname = k_name if k_name not in C_RESERVED else k_name + "_"
                self.ctx.scope.vars[k_name] = k_sym
                syms.append(k_sym)
                if nv == 2:
                    v_name = s.vars[1][0]
                    v_sym = Sym(v_name, vt, "local", d, s.it.lv if has_ptr(vt) else -1)
                    v_sym.cname = v_name if v_name not in C_RESERVED else v_name + "_"
                    v_sym.alias = (vt.k != "struct") and self.assigns_name(s.body, v_name)
                    if v_sym.alias:
                        v_sym.assigned = True
                    self.ctx.scope.vars[v_name] = v_sym
                    syms.append(v_sym)
                s.syms = syms
                self.check_block_stmts(s.body, False, False)
                return
            lvv = s.it.lv if has_ptr(et) else -1
            if mode == "range":
                lvv = -1
            if nv == 2:
                n0, l0, c0 = s.vars[0]
                i_sym = Sym(n0, LONG, "local", d, -1)
                i_sym.cname = n0 if n0 not in C_RESERVED else n0 + "_"
                self.ctx.scope.vars[n0] = i_sym
                syms.append(i_sym)
                n1 = s.vars[1][0]
            elif nv == 1:
                n1 = s.vars[0][0]
                i_sym = None
            vsym = None
            if nv:
                vsym = Sym(n1, et, "local", d, lvv)
                vsym.cname = n1 if n1 not in C_RESERVED else n1 + "_"
                vsym.alias = mode == "slice" and self.assigns_name(s.body, n1)
                if mode in ("range", "count"):
                    vsym.alias = False
                self.ctx.scope.vars[n1] = vsym
                syms.append(vsym)
                if vsym.alias:
                    vsym.assigned = True
            s.syms = syms
            # bounds relation: for i in xs / for i, v in xs  =>  xs[i] is in range while xs and i are untouched
            base = s.it if isinstance(s.it, A.Name) else None
            if mode == "slice" and base is not None and base.sym is not None and base.sym.kind in ("local", "param"):
                if nv == 2 and not self.assigns_name(s.body, base.id) and not self.assigns_name(s.body, s.vars[0][0]):
                    i_sym.bound = base.sym
            self.check_block_stmts(s.body, False, False)
        finally:
            self.ctx.loops -= 1
            self.pop()

    def s_ScopeS(self, s, tail, value_ok):
        c = self.ctx
        self.push()
        try:
            if s.name is not None:
                sy = Sym(s.name, ARENA, "arena", c.depth, rank(c.depth))
                sy.cname = "ar_" + s.name
                c.scope.vars[s.name] = sy
                s.sym = sy
            else:
                c.amb.append(rank(c.depth))
            self.check_block_stmts(s.body, False, False)
        finally:
            if s.name is None:
                c.amb.pop()
            self.pop()

    def s_ElseBlock(self, s, tail, value_ok):
        t = self.expr(s.e)
        if t.k != "res":
            self.fail("E16", s, "else has no error to handle")
        if t.a != VOID:
            pass
        self.block(s.body, False, False)

    def s_MatchS(self, s, tail, value_ok):
        self.x_MatchE(s.m, None, stmt=True, tail=tail)

    # ---- expressions
    def x_Num(self, e, hint):
        v = e.val
        if e.suffix == "u":
            if v >= 2 ** 64:
                self.fail("S6", e, "number too large")
            return UINT if v < 2 ** 32 else ULONG
        if v < 2 ** 31:
            return INT
        if v < 2 ** 63:
            return LONG
        if v < 2 ** 64:
            return ULONG
        self.fail("S6", e, "number too large")

    def x_Real(self, e, hint):
        return REAL

    def x_Char(self, e, hint):
        return BYTE

    def x_Bool(self, e, hint):
        return BOOL

    def x_Nil(self, e, hint):
        return NIL

    def x_Str(self, e, hint):
        e.lv = 0
        for i, p in enumerate(e.parts):
            if isinstance(p, tuple):
                x, fmt = p
                t = self.val(x)
                if not (is_num(t) or t == BOOL or is_bytes(t) or is_unk(t)):
                    self.fail("E2", x, f"cannot print {t}")
                e.lv = self.ctx.amb[-1]
        return STR

    def x_Name(self, e, hint):
        sy = self.lookup(e.id)
        if sy is None:
            raise self.unresolved(e, e.id)
        if e.id.startswith("_") and False:
            pass
        e.sym = sy
        sy.used = True
        e.lv = sy.lv
        return sy.ty

    def x_Unary(self, e, hint):
        op = e.op
        t = self.val(e.e)
        if is_unk(t):
            return UNK
        if op == "-":
            if not is_num(t) and t != BOOL:
                self.fail("E10", e, f"bad operand -{t}")
            e.lv = -1
            return promote(t) if t != REAL else REAL
        if op == "&":
            self.require_lvalue(e.e)
            e.lv = e.e.lv
            return ptr(t)
        if op == "*":
            e.lv = e.e.lv
            if t == STR or t.k == "slice":
                return elem_of(t)
            if t.k == "ptr":
                return t.a
            if t.k == "struct":
                return t
            self.fail("E10", e, f"cannot deref {t}")

    def x_Not(self, e, hint):
        self.truthy(e.e)
        return BOOL

    def x_Bin(self, e, hint):
        op = e.op
        if op in ("and", "or"):
            self.truthy(e.l)
            self.truthy(e.r)
            return BOOL
        if op == "in":
            return self.x_in(e)
        lt = self.val(e.l)
        rt = self.val(e.r, lt if op in CMP else None)
        e.lv = max(e.l.lv, e.r.lv)
        if is_unk(lt) or is_unk(rt):
            return BOOL if op in CMP else UNK
        if op in CMP:
            ok = ((is_num(lt) or lt == BOOL) and (is_num(rt) or rt == BOOL)) or (is_bytes(lt) and is_bytes(rt)) or (
                lt.k in ("ptr", "struct", "slice", "map") and (rt == lt or rt == NIL) and op in ("==", "!=")) or (
                lt == NIL and rt.k in ("ptr", "struct", "slice", "map") and op in ("==", "!=")) or (is_bytes(lt) and rt == NIL)
            if not ok:
                self.fail("E10", e, f"cannot compare {lt} {op} {rt}")
            return BOOL
        if op == "+" and is_bytes(lt) and is_bytes(rt):
            e.lv = self.ctx.amb[-1]
            return STR
        if not ((is_num(lt) or lt == BOOL) and (is_num(rt) or rt == BOOL)):
            self.fail("E10", e, f"bad operands {lt} {op} {rt}")
        if op in BITS or op == "%":
            if lt == REAL or rt == REAL:
                self.fail("E10", e, f"bad operands {lt} {op} {rt}")
            if op in ("<<", ">>"):
                return promote(lt)
        if op in ("/", "%") and isinstance(e.r, A.Num) and e.r.val == 0:
            self.fail("E10", e.r, "division by zero")
        e.lv = -1
        return arith(lt, rt)

    def x_in(self, e):
        lt = self.val(e.l)
        r = e.r
        if isinstance(r, A.Range):
            rt = self.expr(r)
            if not is_int(lt) and not is_unk(lt):
                self.fail("E2", e.l, f"want int got {lt}")
            return BOOL
        rt = self.val(r)
        if is_unk(lt) or is_unk(rt):
            return BOOL
        if rt.k == "map":
            if not assignable(rt.a, lt):
                self.fail("E2", e.l, f"want {rt.a} got {lt}")
            return BOOL
        el = elem_of(rt)
        if el is None or rt.k == "ptr":
            self.fail("E10", e, f"cannot test membership in {rt}")
        if not (assignable(el, lt) or assignable(lt, el)):
            self.fail("E2", e.l, f"want {el} got {lt}")
        return BOOL

    def x_Range(self, e, hint):
        a = self.val(e.lo)
        b = self.val(e.hi)
        for x, t in ((e.lo, a), (e.hi, b)):
            if not is_int(t) and not is_unk(t):
                self.fail("E2", x, f"want int got {t}")
        return Ty("range", promote(arith(a, b)) if not (is_unk(a) or is_unk(b)) else UNK)

    def x_Ternary(self, e, hint):
        self.truthy(e.c)
        a = self.val(e.a, hint)
        b = self.val(e.b, hint if hint else a)
        e.lv = max(e.a.lv, e.b.lv)
        j = join(a, b)
        if j is None:
            self.fail("E2", e.b, f"want {a} got {b}")
        return decay(j)

    def x_PostInc(self, e, hint):
        t = self.val(e.e)
        self.require_lvalue(e.e)
        if not is_int(t) and not is_unk(t):
            self.fail("E10", e, f"cannot {e.op} {t}")
        self.mark_assigned(e.e)
        return t

    def x_Index(self, e, hint):
        bt = self.val(e.e)
        it = self.val(e.i, bt.a if bt.k == "map" else None)
        e.lv = e.e.lv
        if is_unk(bt) or is_unk(it):
            return UNK
        if bt.k == "map":
            self.conv_ok(bt.a, e.i, it)
            e.safe = True
            return bt.n
        if not is_int(it):
            self.fail("E2", e.i, f"want int got {it}")
        el = elem_of(bt)
        if el is None or bt.k == "ptr":
            self.fail("E10", e, f"cannot index {bt}")
        k = self.const_int(e.i)
        if k is not None:
            if k < 0:
                self.fail("B1", e.i, f"index {k} < 0")
            n = bt.n if bt.k == "array" else (self.lit_len(e.e))
            if n is not None:
                if k >= n:
                    self.fail("B1", e.i, f"index {k} >= len {n}")
                e.safe = True
        elif isinstance(e.i, A.Name) and isinstance(e.e, A.Name) and e.i.sym is not None and e.i.sym.bound is not None and e.i.sym.bound is e.e.sym:
            e.safe = True
        return el

    def lit_len(self, b):
        if isinstance(b, A.Str) and all(isinstance(p, bytes) for p in b.parts):
            return sum(len(p) for p in b.parts)
        return None

    def x_Slice(self, e, hint):
        bt = self.val(e.e)
        e.lv = e.e.lv
        lo = hi = None
        for x in (e.lo, e.hi):
            if x is not None:
                t = self.val(x)
                if not is_int(t) and not is_unk(t):
                    self.fail("E2", x, f"want int got {t}")
        lo = self.const_int(e.lo) if e.lo is not None else 0
        hi = self.const_int(e.hi) if e.hi is not None else None
        if lo is not None and lo < 0:
            self.fail("B2", e.lo, f"slice start {lo} < 0")
        if lo is not None and hi is not None and lo > hi:
            self.fail("B2", e, f"slice {lo}..{hi} is inverted")
        if is_unk(bt):
            return UNK
        n = bt.n if bt.k == "array" else self.lit_len(e.e)
        if n is not None and (hi is not None and hi > n or lo is not None and lo > n):
            self.fail("B2", e, f"slice end {hi if hi is not None else lo} > len {n}")
        if bt == STR:
            return STR
        if bt.k in ("slice", "array"):
            return mk_slice(bt.a)
        self.fail("E10", e, f"cannot slice {bt}")

    def _resolve_in_mod(self, imp, name, node, alias=None):
        if alias is not None and name.startswith("_"):
            self.fail("U3", node, f"{name} is private in {alias}")
        if name in imp.fns:
            return "user", imp.fns[name]
        if name in imp.externs:
            return "extern", imp.externs[name]
        if name in imp.variants:
            return "variant", imp.variants[name]
        return None, None

    def resolve_callable(self, name, node=None, mod=None):
        mod = mod or self._cur_mod()
        if name in mod.fns:
            return "user", mod.fns[name]
        if name in mod.externs:
            return "extern", mod.externs[name]
        if name in mod.variants:
            return "variant", mod.variants[name]
        if not name.startswith("_"):
            found = []
            seen_keys = set()
            for alias, imp, _ in mod.import_list:
                if imp.key in seen_keys:
                    continue
                seen_keys.add(imp.key)
                k, obj = self._resolve_in_mod(imp, name, node, alias=None)
                if k is not None:
                    found.append((k, obj))
            if len(found) == 1:
                return found[0]
            if len(found) > 1:
                if node is not None:
                    self.fail("U3", node, f"ambiguous {name}, qualify with module name")
                return None, None
        if name in self.builtins:
            return "builtin", self.builtins[name]
        if name in T.PRIMS:
            return "conv", name
        return None, None

    def x_Field(self, e, hint):
        cur_mod = self._cur_mod()
        # Module-qualified access: `mod.fn(args...)`, `mod.Variant(args...)`
        if isinstance(e.e, A.Name) and self.lookup(e.e.id) is None and e.e.id in cur_mod.imports:
            alias = e.e.id
            imp = cur_mod.imports[alias]
            k, obj = self._resolve_in_mod(imp, e.name, e, alias=alias)
            if k is None:
                self.fail("E1", e, f"undefined {alias}.{e.name}")
            if e.args is None:
                self.fail("E5", e, f"{alias}.{e.name} is a function, call it")
            call = A.Call(e.line, e.col, A.Name(e.line, e.col, e.name), list(e.args))
            call.kind = k
            if k == "user":
                t = self.call_user(call, obj)
            elif k == "extern":
                t = self.call_extern(call, obj)
            else:
                t = self.call_variant(call, obj)
            call.ty = t
            e.kind = "call"
            e.call = call
            e.lv = call.lv
            return t

        bt = self.val(e.e)
        if is_unk(bt):
            e.kind = "field"
            return UNK
        if bt.k == "struct" and e.args is None:
            st = self.structs[bt.a]
            if e.name in st.fields:
                e.kind = "field"
                e.lv = e.e.lv
                return st.fields[e.name]
        if e.name == "len" and e.args is None and (bt == STR or bt.k in ("slice", "array", "map")):
            e.kind = "len"
            return LONG
        call = A.Call(e.line, e.col, A.Name(e.line, e.col, e.name), [e.e] + (e.args or []))
        ck, _ = self.resolve_callable(e.name, e)
        if ck is None:
            if bt.k == "struct":
                self.fail("E6", e, f"{bt} has no field {e.name}")
            self.fail("E6", e, f"{bt} has no {e.name}")
        e.kind = "call"
        e.call = call
        t = self.expr_checked_self(call, e.e)
        e.lv = call.lv
        return t

    def expr_checked_self(self, call, first):
        """First argument is an already-checked expression (avoid double evaluation of types)."""
        t = self.expr(call)
        return t

    def x_Call(self, e, hint):
        f = e.fn
        if not isinstance(f, A.Name):
            self.fail("E5", e, "not callable")
        k, obj = self.resolve_callable(f.id, f)
        if k is None:
            if self.lookup(f.id) is not None:
                self.fail("E5", e, f"{f.id} is not a function")
            self.fail("E1", f, f"undefined {f.id}")
        e.kind = k
        if k == "user":
            return self.call_user(e, obj)
        if k == "extern":
            return self.call_extern(e, obj)
        if k == "variant":
            return self.call_variant(e, obj)
        if k == "conv":
            return self.call_conv(e)
        return self.call_builtin(e, obj)

    def eval_args(self, e, hints=None):
        ts = []
        for i, a in enumerate(e.args):
            h = hints[i] if hints and i < len(hints) else None
            ts.append(decay(self.val(a, h)) if not (a.ty is not None and False) else a.ty)
        return ts

    def amb_lv(self, e, args):
        return max([self.ctx.amb[-1]] + [a.lv for a in args if has_ptr(a.ty or VOID)])

    def call_user(self, e, fn):
        n, nd = len(fn.params), sum(1 for p in fn.params if p.default is not None)
        got = len(e.args)
        if got > n or got < n - nd:
            self.fail("E3", e, f"want {n if nd == 0 else str(n - nd) + '..' + str(n)} args got {got}")
        ptys, full = [], list(e.args)
        fn_mod = fn.module or self.root_mod
        for i, p in enumerate(fn.params):
            if i < got:
                a = e.args[i]
                pt = self.resolve(p.tyn, fn_mod) if p.tyn is not None else None
                t = self.val(a, pt)
                if pt is not None:
                    self.conv_ok(pt, a, t)
                    ptys.append(pt)
                else:
                    if t == NIL:
                        self.fail("E7", a, "cannot infer type of nil")
                    ptys.append(decay(t))
            else:
                d = copy.deepcopy(p.default)
                pt = self.resolve(p.tyn, fn_mod) if p.tyn is not None else None
                prev_mod = self.ctx.module
                self.ctx.module = fn_mod
                try:
                    t = self.val(d, pt)
                finally:
                    self.ctx.module = prev_mod
                if pt is not None:
                    self.conv_ok(pt, d, t)
                ptys.append(pt if pt is not None else decay(t))
                full.append(d)
        if any(is_unk(t) for t in ptys):
            self.unk = True
            inst = None
            self.unk_call = True
            return UNK
        inst = self.get_inst(fn, ptys)
        e.target, e.full = inst, full
        # arena effects: a callee that stores ambient allocations into a parameter
        amb = self.ctx.amb[-1]
        for pi in inst.effects:
            if pi < len(full) and amb >= 4 and has_ptr(full[pi].ty) and full[pi].lv != -1 and full[pi].lv < amb:
                self.fail("M1", full[pi], "escape: callee stores scope data into a longer-lived argument")
        e.lv = self.amb_lv(e, full) if has_ptr(inst.ret) else -1
        return res(inst.ret) if inst.fallible else inst.ret

    def call_extern(self, e, x):
        if len(e.args) != len(x.ptys):
            self.fail("E3", e, f"want {len(x.ptys)} args got {len(e.args)}")
        for a, pt in zip(e.args, x.ptys):
            t = self.val(a, pt)
            self.conv_ok(pt, a, t)
        e.target, e.full = x, list(e.args)
        e.lv = self.ctx.amb[-1] if has_ptr(x.ret) else -1
        return x.ret

    def call_variant(self, e, vinfo=None):
        si, idx = vinfo if vinfo is not None else self.variants[e.fn.id]
        vn, vt = si.variants[idx]
        want = 1 if vt is not None else 0
        if len(e.args) != want:
            self.fail("E3", e, f"want {want} args got {len(e.args)}")
        if vt is not None:
            a = e.args[0]
            t = self.val(a, vt)
            self.conv_ok(vt, a, t)
            e.lv = a.lv
        e.target = (si, idx)
        e.full = list(e.args)
        return sumt(si.uid)

    def call_conv(self, e):
        name = e.fn.id
        if len(e.args) != 1:
            self.fail("E3", e, f"want 1 args got {len(e.args)}")
        a = e.args[0]
        t = self.val(a)
        dst = T.PRIMS[name]
        e.full = [a]
        e.lv = -1
        if is_unk(t):
            return UNK
        if dst == STR:
            if is_bytes(t) or (t.k == "array" and t.a == BYTE):
                e.target = "str_view"
                e.lv = a.lv
                return STR
            if is_num(t) or t == BOOL:
                e.target = "str_fmt"
                e.lv = self.ctx.amb[-1]
                return STR
            self.fail("E2", a, f"cannot convert {t} to str")
        if is_bytes(t) and dst in (INT, LONG, UINT, ULONG, REAL, BYTE):
            e.target = "parse"
            return res(dst)
        if (is_num(t) or t == BOOL) and (is_num(dst) or dst == BOOL):
            e.target = "cast"
            return dst
        self.fail("E2", a, f"cannot convert {t} to {dst}")

    def call_builtin(self, e, b):
        e.target = b
        n = b.name
        if n in INTRINSICS:
            return getattr(self, "i_" + n)(e, b)
        if len(e.args) != len(b.params):
            self.fail("E3", e, f"want {len(b.params)} args got {len(e.args)}")
        for a, pt in zip(e.args, b.params):
            t = self.val(a, pt)
            self.conv_ok(pt, a, t)
        e.full = list(e.args)
        if n in ("trim", "upper"):
            e.lv = e.args[0].lv
        elif n == "split":
            e.lv = max(self.ctx.amb[-1], e.args[0].lv)
        elif has_ptr(b.ret):
            e.lv = self.ctx.amb[-1]
        return res(b.ret) if b.fallible else b.ret

    def i_print(self, e, b):
        if len(e.args) != 1:
            self.fail("E3", e, f"want 1 args got {len(e.args)}")
        a = e.args[0]
        t = self.val(a)
        if not (is_num(t) or t == BOOL or is_bytes(t) or is_unk(t)):
            self.fail("E2", a, f"cannot print {t}")
        e.full = [a]
        return VOID

    def i_swap(self, e, b):
        if len(e.args) != 2:
            self.fail("E3", e, f"want 2 args got {len(e.args)}")
        a, c = e.args
        ta, tc = self.val(a), self.val(c)
        self.require_lvalue(a)
        self.require_lvalue(c)
        if not (is_unk(ta) or is_unk(tc)) and ta != tc:
            self.fail("E2", c, f"want {ta} got {tc}")
        self.mark_assigned(a)
        self.mark_assigned(c)
        e.full = [a, c]
        return VOID

    def i_sorted(self, e, b):
        if len(e.args) != 1:
            self.fail("E3", e, f"want 1 args got {len(e.args)}")
        a = e.args[0]
        t = self.val(a)
        if not is_unk(t):
            el = elem_of(t)
            if el is None or t.k == "ptr" or not (is_num(el) or el == STR):
                self.fail("E2", a, f"want slice of numbers got {t}")
        e.full = [a]
        return BOOL

    def i_len(self, e, b):
        if len(e.args) != 1:
            self.fail("E3", e, f"want 1 args got {len(e.args)}")
        a = e.args[0]
        t = self.val(a)
        if not (is_unk(t) or t == STR or t.k in ("slice", "array", "map")):
            self.fail("E2", a, f"want slice or map got {t}")
        e.full = [a]
        return LONG

    def i_int(self, e, b):
        return self.call_conv_named(e, "int")

    def i_real(self, e, b):
        return self.call_conv_named(e, "real")

    def i_str(self, e, b):
        return self.call_conv_named(e, "str")

    def i_push(self, e, b):
        if len(e.args) != 2:
            self.fail("E3", e, f"want 2 args got {len(e.args)}")
        a, v = e.args
        ta = self.val(a)
        self.require_lvalue(a)
        if is_unk(ta):
            self.val(v)
            e.full = [a, v]
            return VOID
        if not (ta == STR or ta.k == "slice"):
            self.fail("E2", a, f"push wants slice got {ta}")
        el = elem_of(ta)
        tv = self.val(v, el)
        self.conv_ok(el, v, tv)
        # Arena escape check: pushing allocates buffer in ambient arena and stores v
        amb_dummy = A.Node(e.line, e.col)
        amb_dummy.ty = ta
        amb_dummy.lv = self.ctx.amb[-1]
        self.check_store(a, amb_dummy, ta)
        if has_ptr(el):
            self.check_store(a, v, el)
        self.mark_assigned(a)
        e.full = [a, v]
        return VOID

    def _resolve_fn_arg(self, arg):
        cur_mod = self._cur_mod()
        if isinstance(arg, A.Name):
            k, obj = self.resolve_callable(arg.id, arg, cur_mod)
            if k == "user":
                return obj
            self.fail("E2", arg, f"{arg.id} is not a user function")
        if isinstance(arg, A.Field) and arg.args is None and isinstance(arg.e, A.Name) and arg.e.id in cur_mod.imports:
            imp = cur_mod.imports[arg.e.id]
            k, obj = self._resolve_in_mod(imp, arg.name, arg, alias=arg.e.id)
            if k == "user":
                return obj
            self.fail("E2", arg, f"{arg.e.id}.{arg.name} is not a user function")
        self.fail("E2", arg, "sort comparator must be a function name")

    def i_sort(self, e, b):
        if len(e.args) not in (1, 2):
            self.fail("E3", e, f"want 1..2 args got {len(e.args)}")
        a = e.args[0]
        ta = self.val(a)
        e.cmp_inst = None
        if is_unk(ta):
            e.full = [a]
            return VOID
        el = elem_of(ta)
        if el is None or ta.k == "ptr":
            self.fail("E2", a, f"want slice got {ta}")
        if len(e.args) == 1:
            if not (is_num(el) or is_bytes(el)):
                self.fail("E2", a, f"cannot sort {ta} without comparator")
            e.full = [a]
            return VOID
        fn = self._resolve_fn_arg(e.args[1])
        if len(fn.params) != 2:
            self.fail("E3", e.args[1], f"sort comparator must take 2 args, got {len(fn.params)}")
        fn_mod = fn.module or self.root_mod
        ptys = []
        for p in fn.params:
            if p.tyn is not None:
                pt = self.resolve(p.tyn, fn_mod)
                if not assignable(pt, el):
                    self.fail("E2", e.args[1], f"comparator param wants {pt} got {el}")
                ptys.append(pt)
            else:
                ptys.append(el)
        inst = self.get_inst(fn, ptys)
        if inst.fallible:
            self.fail("E2", e.args[1], "sort comparator cannot be fallible")
        if not (is_unk(inst.ret) or inst.ret == BOOL or is_int(inst.ret)):
            self.fail("E2", e.args[1], f"sort comparator must return bool or int, got {inst.ret}")
        e.cmp_inst = inst
        e.full = [a]
        return VOID

    def call_conv_named(self, e, name):
        e.fn = A.Name(e.fn.line, e.fn.col, name)
        e.kind = "conv"
        return self.call_conv(e)

    # ---- struct / map / new / arrays
    def x_StructLit(self, e, hint):
        ty = self._lookup_type(e.name, self._cur_mod(), e)
        if ty.k == "sum":
            self.fail("E5", e, f"{e.name} is a sum type, use a variant")
        if ty.k != "struct":
            self.fail("E1", e, f"undefined type {e.name}")
        st = self.structs[ty.a]
        e.decl = st
        seen = set()
        lv = self.ctx.amb[-1]
        for (fname, x, l, c) in e.inits:
            if fname not in st.fields:
                raise CompileError("E6", l, c, f"{e.name} has no field {fname}")
            if fname in seen:
                raise CompileError("E4", l, c, f"duplicate field {fname}")
            seen.add(fname)
            ft = st.fields[fname]
            t = self.val(x, ft)
            self.conv_ok(ft, x, t)
            if has_ptr(ft) and x.lv > lv:
                lv = x.lv
        e.defaults = []
        st_mod = st.module or self.root_mod
        for fname, d in st.defaults.items():
            if d is not None and fname not in seen:
                dd = copy.deepcopy(d)
                prev_mod = self.ctx.module
                self.ctx.module = st_mod
                try:
                    t = self.val(dd, st.fields[fname])
                finally:
                    self.ctx.module = prev_mod
                self.conv_ok(st.fields[fname], dd, t)
                e.defaults.append((fname, dd))
        e.lv = lv
        return struct(st.uid)

    def x_MapLit(self, e, hint):
        mt = self.resolve(e.tyn)
        if mt.k != "map":
            self.fail("E2", e, f"want map type got {mt}")
        lv = self.ctx.amb[-1]
        for ke, ve in e.pairs:
            kt = self.val(ke, mt.a)
            self.conv_ok(mt.a, ke, kt)
            vt = self.val(ve, mt.n)
            self.conv_ok(mt.n, ve, vt)
            if has_ptr(mt.a) and ke.lv > lv:
                lv = ke.lv
            if has_ptr(mt.n) and ve.lv > lv:
                lv = ve.lv
        e.lv = lv
        return mt

    def x_New(self, e, hint):
        c = self.ctx
        t = self.resolve(e.tyn)
        if e.count is not None:
            ct = self.val(e.count)
            if not is_int(ct) and not is_unk(ct):
                self.fail("E2", e.count, f"want int got {ct}")
            r = mk_slice(t)
        else:
            r = t if t.k in ("struct", "map") else ptr(t)
            if t.k == "sum":
                r = ptr(t)
        lv = c.amb[-1]
        if e.arena is not None:
            sy = self.lookup(e.arena)
            if sy is None or sy.ty != ARENA:
                self.fail("E1", e, f"undefined arena {e.arena}")
            e.ar_sym = sy
            lv = sy.lv
        e.lv = lv
        return r

    def x_ArrayLit(self, e, hint):
        et = None
        for x in e.items:
            h = hint.a if hint is not None and hint.k in ("slice", "array") else et
            t = self.val(x, h)
            if et is None or is_unk(et):
                et = decay(t)
            else:
                j = join(et, decay(t))
                if j is None:
                    self.fail("E2", x, f"want {et} got {t}")
                et = j
        if et == NIL:
            self.fail("E7", e, "cannot infer element type")
        e.lv = max([self.ctx.amb[-1]] + [x.lv for x in e.items if has_ptr(x.ty)])
        return arr(et, len(e.items))

    def x_Comp(self, e, hint):
        self.push()
        try:
            mode, et, it_t = self.iter_elem(e.it, e)
            nv = len(e.vars)
            if mode in ("range", "count") and nv != 1 or nv > 2:
                self.fail("E3", e, "bad loop variables")
            d = self.ctx.depth
            syms = []
            if mode == "map":
                kt, vt = it_t.a, it_t.n
                s0 = Sym(e.vars[0][0], kt, "local", d, e.it.lv if has_ptr(kt) else -1)
                s0.cname = s0.name if s0.name not in C_RESERVED else s0.name + "_"
                self.ctx.scope.vars[s0.name] = s0
                syms.append(s0)
                if nv == 2:
                    s1 = Sym(e.vars[1][0], vt, "local", d, e.it.lv if has_ptr(vt) else -1)
                    s1.cname = s1.name if s1.name not in C_RESERVED else s1.name + "_"
                    self.ctx.scope.vars[s1.name] = s1
                    syms.append(s1)
            else:
                if nv == 2:
                    s0 = Sym(e.vars[0][0], LONG, "local", d, -1)
                    s0.cname = s0.name if s0.name not in C_RESERVED else s0.name + "_"
                    self.ctx.scope.vars[s0.name] = s0
                    syms.append(s0)
                s1 = Sym(e.vars[-1][0], et, "local", d, e.it.lv if has_ptr(et) else -1)
                s1.cname = s1.name if s1.name not in C_RESERVED else s1.name + "_"
                self.ctx.scope.vars[s1.name] = s1
                syms.append(s1)
            e.syms, e.mode = syms, mode
            t = self.val(e.e)
            e.lv = max(self.ctx.amb[-1], e.e.lv if has_ptr(t) else -1)
            return mk_slice(decay(t))
        finally:
            self.pop()

    # ---- error handling expressions
    def x_Try(self, e, hint):
        t = self.expr(e.e)
        if t.k != "res":
            if is_unk(t):
                return UNK
            self.fail("E9", e, "? needs a fallible call")
        self.ctx.fallible = True
        e.lv = e.e.lv
        return t.a

    def has_trap(self, x):
        for n in walk(x):
            if isinstance(n, A.Index) and not n.safe:
                return True
            if isinstance(n, A.Slice):
                return True
            if isinstance(n, A.Unary) and n.op == "*" and n.e.ty is not None and (n.e.ty == STR or n.e.ty.k == "slice"):
                return True
        return False

    def x_Else(self, e, hint):
        t = self.expr(e.e)
        alt = e.alt
        if isinstance(alt, A.Stmt):
            self.stmt(alt, False, False)
            at = None
        else:
            at = self.val(alt, t.a if t.k == "res" else t)
        if t.k == "res":
            inner = t.a
            if at is not None:
                if inner == VOID:
                    self.fail("E2", alt, "want no value after else")
                if not assignable(inner, at):
                    j = join(inner, at)
                    if j is None:
                        self.fail("E2", alt, f"want {inner} got {at}")
                    inner = j
            e.lv = max(e.e.lv, alt.lv if at is not None and has_ptr(at) else -1)
            e.mode = "err"
            return inner
        if is_unk(t):
            return UNK
        if not self.has_trap(e.e):
            self.fail("E16", e, "else has nothing to catch")
        e.mode = "oob"
        if at is not None and not assignable(t, at):
            self.fail("E2", alt, f"want {t} got {at}")
        e.lv = max(e.e.lv, alt.lv if at is not None and has_ptr(at) else -1)
        return t

    def _block_exits(self, stmts):
        if not stmts:
            return False
        last = stmts[-1]
        if isinstance(last, (A.Ret, A.ErrS, A.Break, A.Continue)):
            return True
        if isinstance(last, A.If) and last.els is not None:
            return all(self._block_exits(b) for b in last.bodies) and self._block_exits(last.els)
        if isinstance(last, A.ScopeS):
            return self._block_exits(last.body)
        return False

    def x_ElseBlock(self, e, hint):
        t = self.expr(e.e)
        if t.k == "res":
            self.block(e.body, False, False)
            if t.a != VOID and not self._block_exits(e.body):
                self.fail("S4", e, "else block expression must exit (ret/err/break/continue)")
            e.mode = "err"
            e.lv = e.e.lv if has_ptr(t.a) else -1
            return t.a
        if is_unk(t):
            self.block(e.body, False, False)
            return UNK
        if not self.has_trap(e.e):
            self.fail("E16", e, "else has nothing to catch")
        self.block(e.body, False, False)
        if t != VOID and not self._block_exits(e.body):
            self.fail("S4", e, "else block expression must exit (ret/err/break/continue)")
        e.mode = "oob"
        e.lv = e.e.lv if has_ptr(t) else -1
        return t

    def x_AssignE(self, e, hint):
        self.fail("S4", e, "assignment only in a condition")

    # ---- match
    def x_MatchE(self, m, hint, stmt=False, tail=False):
        st = self.val(m.subject)
        m.is_expr = not stmt
        rt = None
        seen = set()
        sub_sum = self.sums.get(st.a) if st.k == "sum" else None
        for arm in m.arms:
            self.push()
            try:
                p = arm.pat
                if isinstance(p, tuple):
                    vn, bn, l, c, bl, bc = p
                    vname = vn.split(".", 1)[1] if "." in vn else vn
                    if sub_sum is None or vname not in [v for v, _ in sub_sum.variants]:
                        raise CompileError("E12", l, c, f"{vn} is not a variant of {st}")
                    idx = [v for v, _ in sub_sum.variants].index(vname)
                    vt = sub_sum.variants[idx][1]
                    if vt is None:
                        raise CompileError("E12", bl, bc, f"variant {vn} has no payload")
                    sy = Sym(bn, vt, "local", self.ctx.depth, m.subject.lv if has_ptr(vt) else -1)
                    sy.cname = bn if bn not in C_RESERVED else bn + "_"
                    self.ctx.scope.vars[bn] = sy
                    arm.sym, arm.variant = sy, idx
                    seen.add(idx)
                elif sub_sum is not None:
                    vname = None
                    if isinstance(p, A.Name):
                        vname = p.id
                    elif isinstance(p, A.Field) and p.args is None and isinstance(p.e, A.Name):
                        vname = p.name
                    if vname is not None and vname in [v for v, _ in sub_sum.variants]:
                        arm.variant = [v for v, _ in sub_sum.variants].index(vname)
                        if sub_sum.variants[arm.variant][1] is not None:
                            self.fail("E12", p, f"variant {vname} needs a binding")
                        seen.add(arm.variant)
                    else:
                        self.fail("E12", p, f"want a variant of {st}")
                else:
                    pt = self.val(p, st)
                    if not is_unk(st) and not is_unk(pt) and not (assignable(st, pt) or assignable(pt, st) or (is_bytes(st) and is_bytes(pt))):
                        self.fail("E2", p, f"want {st} got {pt}")
                if m.is_expr:
                    rt = self.arm_value(arm.body, rt, m)
                else:
                    self.stmt(arm.body, tail, False)
            except CompileError as e:
                self.report(e)
            finally:
                self.pop()
        if m.els is not None:
            self.push()
            try:
                if m.is_expr:
                    rt = self.arm_value(m.els, rt, m)
                else:
                    self.stmt(m.els, tail, False)
            except CompileError as e:
                self.report(e)
            finally:
                self.pop()
        elif sub_sum is not None:
            miss = [v for i, (v, _) in enumerate(sub_sum.variants) if i not in seen]
            if miss:
                self.fail("E12", m, f"match not exhaustive: missing {', '.join(miss)}")
        elif m.is_expr:
            self.fail("E12", m, "match expression needs else")
        if m.is_expr:
            lvs = [a.body.e.lv for a in m.arms if isinstance(a.body, A.ExprS) and a.body.e.ty is not None and has_ptr(a.body.e.ty)]
            m.lv = max(lvs) if lvs else -1
            return rt if rt is not None else UNK
        return VOID

    def arm_value(self, body, rt, m):
        if not isinstance(body, A.ExprS):
            self.fail("E12", body, "match arm must be an expression")
        t = self.val(body.e, rt)
        if rt is None:
            return decay(t)
        j = join(rt, decay(t))
        if j is None:
            self.fail("E2", body.e, f"want {rt} got {t}")
        return j


def check(prog, **kw):
    ck = Checker(prog, **kw)
    body, insts = ck.run()
    return ck, body, insts
