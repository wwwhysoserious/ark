"""Portable C99 backend with tree-shaking, arenas, error values, bounds checks, and extern "C"."""
from . import nodes as A
from . import tys as T
from . import core
from .tys import (
    INT, LONG, UINT, ULONG, BYTE, REAL, BOOL, STR, VOID, NIL, UNK, BYTES,
    is_int, is_num, is_bytes, elem_of, arith, decay, mk_slice, res, Ty,
)

PRIM_C = {
    "int": "int32_t",
    "long": "int64_t",
    "uint": "uint32_t",
    "ulong": "uint64_t",
    "byte": "uint8_t",
    "real": "double",
    "bool": "bool",
    "void": "void",
}

PRIM_MANGLE = {
    "int": "i32",
    "long": "i64",
    "uint": "u32",
    "ulong": "u64",
    "byte": "u8",
    "real": "f64",
    "bool": "bool",
    "void": "void",
    "str": "str",
}

EXTERN_PRIM_C = {
    "int": "int",
    "long": "long",
    "uint": "unsigned int",
    "ulong": "unsigned long",
    "byte": "unsigned char",
    "real": "double",
    "bool": "bool",
    "void": "void",
    "str": "const char *",
}


def c_bytes_lit(b: bytes) -> str:
    out = ['"']
    for ch in b:
        if ch == 34:
            out.append('\\"')
        elif ch == 92:
            out.append('\\\\')
        elif ch == 10:
            out.append('\\n')
        elif ch == 13:
            out.append('\\r')
        elif ch == 9:
            out.append('\\t')
        elif 32 <= ch < 127:
            out.append(chr(ch))
        else:
            out.append(f'\\{ch:03o}')
    out.append('"')
    return "".join(out)


class CodegenC:
    def __init__(self, ck, main_body, insts, no_bounds=False, reachable_globals=None):
        self.ck = ck
        self.main_body = main_body
        self.insts = insts
        self.no_bounds = no_bounds
        self.reachable_globals = reachable_globals
        _, _, self.secs = core.load()

        # tree-shaken collections
        self.used_secs = set()
        self.used_incs = set(["<stdint.h>", "<stdbool.h>", "<stddef.h>"])
        self.used_structs = []  # ordered uids
        self.used_sums = []     # ordered uids
        self.used_slices = {}   # mangle -> elem Ty
        self.used_maps = {}     # mangle -> (key Ty, val Ty)
        self.used_pushes = {}   # mangle -> slice Ty
        self.used_def_sorts = {}  # mangle -> elem Ty
        self.used_cmp_sorts = {}  # (mangle, inst.cname) -> (elem Ty, inst)
        self.used_res = {}      # mangle -> inner Ty
        self.used_externs = []  # ordered ExternInfo
        self.used_args = False
        self.used_globals = set()

        # emission state
        self.tmp_n = 0
        self.cur_lines = []
        self.indent = 1
        self.cleanups = []      # stack of {"kind": "fn"|"loop"|"block", "items": [...]}
        self.oob_stack = []     # stack of label names for `else` OOB catching
        self.cur_inst = None    # None when generating main
        self.in_cleanup = False

        # assign unique deterministic C names for monomorphised instances
        seen_names = {}
        for inst in self.insts:
            mod = inst.fn.module
            if mod is not None and getattr(mod, "mtag", ""):
                base = f"akm_{mod.mtag}_{inst.fn.name}"
            else:
                base = "akf_" + inst.fn.name
            n = seen_names.get(base, 0)
            seen_names[base] = n + 1
            inst.cname = base if n == 0 else f"{base}_{n}"

    # ---- helpers
    def tmp(self, pfx="_t"):
        self.tmp_n += 1
        return f"{pfx}{self.tmp_n}"

    def emit(self, line):
        self.cur_lines.append("    " * self.indent + line)

    def need_sec(self, name):
        if name in self.used_secs:
            return
        self.used_secs.add(name)
        sec = self.secs.get(name)
        if not sec:
            return
        for h in sec["inc"]:
            self.used_incs.add(h)
        for d in sec["deps"]:
            self.need_sec(d)
        for t in sec["types"]:
            self._need_named_type(t)

    def _need_named_type(self, tname):
        if tname == "sl_str":
            self.need_slice(STR)
        elif tname == "res_void":
            self.need_res(VOID)
        elif tname == "res_str":
            self.need_res(STR)
        elif tname == "res_i32":
            self.need_res(INT)
        elif tname == "res_i64":
            self.need_res(LONG)
        elif tname == "res_u32":
            self.need_res(UINT)
        elif tname == "res_u64":
            self.need_res(ULONG)
        elif tname == "res_u8":
            self.need_res(BYTE)
        elif tname == "res_f64":
            self.need_res(REAL)

    def struct_cname(self, uid):
        return self.ck.structs[uid].cname

    def sum_cname(self, uid):
        return self.ck.sums[uid].cname

    def mangle(self, t):
        if t == STR or t == BYTES:
            return "str"
        if t.k in PRIM_MANGLE:
            return PRIM_MANGLE[t.k]
        if t.k == "slice":
            return "sl_" + self.mangle(t.a)
        if t.k == "ptr":
            return "p_" + self.mangle(t.a)
        if t.k == "struct":
            return "S_" + self.struct_cname(t.a)
        if t.k == "sum":
            return "U_" + self.sum_cname(t.a)
        if t.k == "map":
            return f"M_{self.mangle(t.a)}_{self.mangle(t.n)}"
        if t.k == "array":
            return f"a{t.n}_{self.mangle(t.a)}"
        if t.k == "res":
            return "res_" + self.mangle(t.a)
        return "v"

    def need_struct(self, name):
        if name in self.used_structs:
            return
        self.used_structs.append(name)
        st = self.ck.structs[name]
        for ft in st.fields.values():
            self.touch_type(ft)

    def need_sum(self, name):
        if name in self.used_sums:
            return
        self.used_sums.append(name)
        si = self.ck.sums[name]
        for _, vt in si.variants:
            if vt is not None:
                self.touch_type(vt)

    def need_slice(self, elem):
        if elem == BYTE:
            self.need_sec("str")
            return "ak_str"
        self.touch_type(elem)
        m = self.mangle(elem)
        if m not in self.used_slices:
            self.used_slices[m] = elem
        return f"ak_sl_{m}"

    def need_map(self, kt, vt):
        self.touch_type(kt)
        self.touch_type(vt)
        self.need_sec("arena")
        self.used_incs.add("<string.h>")
        if is_bytes(kt):
            self.need_sec("str_eq")
            self.need_sec("map_hash_str")
        else:
            self.need_sec("map_hash_u64")
        m = f"{self.mangle(kt)}_{self.mangle(vt)}"
        if m not in self.used_maps:
            self.used_maps[m] = (kt, vt)
        return f"ak_map_{m}"

    def need_push(self, sl_ty):
        self.need_sec("arena")
        self.used_incs.add("<string.h>")
        if is_bytes(sl_ty):
            self.need_sec("str")
            m = "bytes"  # distinct from the "str" key of a []str slice's push helper
        else:
            self.need_slice(sl_ty.a)
            m = self.mangle(sl_ty.a)
        if m not in self.used_pushes:
            self.used_pushes[m] = sl_ty
        return f"ak_push_{m}"

    def need_def_sort(self, el):
        self.used_incs.add("<stdlib.h>")
        self.touch_type(el)
        if is_bytes(el):
            self.need_sec("str_cmp")
        m = self.mangle(el)
        if m not in self.used_def_sorts:
            self.used_def_sorts[m] = el
        return f"ak_scmp_{m}"

    def need_cmp_sort(self, el, inst):
        self.used_incs.add("<stdlib.h>")
        self.touch_type(el)
        m = self.mangle(el)
        key = (m, inst.cname)
        if key not in self.used_cmp_sorts:
            self.used_cmp_sorts[key] = (el, inst)
        return f"ak_ccmp_{m}_{inst.cname}"

    def need_res(self, inner):
        if inner != VOID:
            self.touch_type(inner)
        m = self.mangle(inner)
        if m not in self.used_res:
            self.used_res[m] = inner
        return f"ak_res_{m}"

    def touch_type(self, t):
        if t is None or t == VOID or t == UNK or t == NIL:
            return
        if is_bytes(t):
            self.need_sec("str")
        elif t.k == "slice":
            self.need_slice(t.a)
        elif t.k == "map":
            self.need_map(t.a, t.n)
        elif t.k == "array":
            self.touch_type(t.a)
        elif t.k == "ptr":
            self.touch_type(t.a)
        elif t.k == "struct":
            self.need_struct(t.a)
        elif t.k == "sum":
            self.need_sum(t.a)
        elif t.k == "res":
            self.need_res(t.a)

    def c_type(self, t):
        if t is None or t == VOID or t == UNK:
            return "void"
        if t.k in PRIM_C:
            return PRIM_C[t.k]
        if is_bytes(t):
            self.need_sec("str")
            return "ak_str"
        if t.k == "slice":
            return self.need_slice(t.a)
        if t.k == "map":
            return self.need_map(t.a, t.n)
        if t.k == "struct":
            self.need_struct(t.a)
            return f"{self.struct_cname(t.a)} *"
        if t.k == "sum":
            self.need_sum(t.a)
            return self.sum_cname(t.a)
        if t.k == "ptr":
            return f"{self.c_type(t.a)} *"
        if t.k == "res":
            return self.need_res(t.a)
        if t.k == "array":
            return self.need_slice(t.a)
        return "int32_t"

    def c_storage_type(self, t):
        """Element storage type inside []T or [N]T: structs are stored inline by value."""
        if t.k == "struct":
            self.need_struct(t.a)
            return self.struct_cname(t.a)
        return self.c_type(t)

    def c_decl(self, t, name, init_zero=False):
        if t.k == "array":
            st = self.c_storage_type(t.a)
            z = " = {0}" if init_zero else ""
            return f"{st} {name}[{t.n}]{z}"
        ct = self.c_type(t)
        if init_zero:
            return f"{ct} {name} = {self.c_zero(t)}"
        return f"{ct} {name}"

    def c_zero(self, t):
        if t.k in ("int", "long", "uint", "ulong", "byte"):
            return "0"
        if t == REAL:
            return "0.0"
        if t == BOOL:
            return "false"
        if t.k in ("ptr", "struct", "map"):
            return "NULL"
        return f"({self.c_type(t)}){{0}}"

    def c_extern_type(self, t):
        if t.k in EXTERN_PRIM_C:
            return EXTERN_PRIM_C[t.k]
        if t.k == "ptr":
            if t.a == BYTE:
                return "unsigned char *"
            return f"{self.c_extern_type(t.a)} *"
        if t.k == "slice":
            return self.c_type(t)
        return self.c_type(t)

    def cur_ret_c(self):
        if self.cur_inst is None:
            return "int"
        if self.cur_inst.fallible:
            return self.need_res(self.cur_inst.ret)
        return self.c_type(self.cur_inst.ret)

    def cur_ret_ty(self):
        return INT if self.cur_inst is None else self.cur_inst.ret

    # ---- cleanup stack
    def push_frame(self, kind):
        self.cleanups.append({"kind": kind, "items": []})

    def pop_frame(self, emit_now=True):
        fr = self.cleanups.pop()
        if emit_now and fr["items"]:
            self._emit_cleanup_items(fr["items"])

    def add_cleanup(self, item):
        self.cleanups[-1]["items"].append(item)

    def _emit_cleanup_items(self, items):
        prev = self.in_cleanup
        self.in_cleanup = True
        try:
            for item in reversed(items):
                k = item[0]
                if k == "stmt":
                    self.gen_stmt(item[1])
                elif k == "amb":
                    _, pv, av = item
                    self.emit(f"ak_amb = {pv};")
                    self.emit(f"ak_arena_free(&{av});")
                elif k == "arena":
                    _, av = item
                    self.emit(f"ak_arena_free(&{av});")
        finally:
            self.in_cleanup = prev

    def emit_cleanups_until(self, stop_kind):
        """Emit cleanups from innermost frame out through stop_kind ('loop' or 'fn')."""
        for fr in reversed(self.cleanups):
            if fr["items"]:
                self._emit_cleanup_items(fr["items"])
            if fr["kind"] == stop_kind:
                break

    # ---- top-level driver
    def generate(self):
        # 1. Generate all function bodies first (populates used_* sets)
        fn_bodies = []
        fn_protos = []
        for inst in self.insts:
            self.cur_inst = inst
            self.cur_lines = []
            self.indent = 1
            self.cleanups = []
            self.oob_stack = []
            self.push_frame("fn")

            ret_c = self.cur_ret_c()
            if inst.params:
                plist = ", ".join(f"{self.c_type(p.ty)} {p.cname}" for p in inst.params)
            else:
                plist = "void"
            proto = f"static {ret_c} {inst.cname}({plist})"
            fn_protos.append(proto + ";")

            for p in inst.params:
                if not p.used:
                    self.emit(f"(void){p.cname};")

            self.gen_stmts(inst.body)
            self.pop_frame(emit_now=True)

            # Ensure non-void / fallible functions always have a return on fallthrough
            if not self._ends_with_terminator(inst.body):
                if inst.fallible:
                    if inst.ret == VOID:
                        self.emit(f"return ({ret_c}){{0}};")
                    else:
                        self.emit(f"return ({ret_c}){{0, {self.c_zero(inst.ret)}}};")
                elif inst.ret != VOID:
                    self.emit(f"return {self.c_zero(inst.ret)};")

            fn_bodies.append(f"{proto} {{\n" + "\n".join(self.cur_lines) + "\n}\n")

        # 2. Generate main()
        self.cur_inst = None
        self.cur_lines = []
        self.indent = 1
        self.cleanups = []
        self.oob_stack = []
        self.push_frame("fn")

        # Touch global types
        for sy in self.ck.globals.values():
            if self.reachable_globals is None or sy.name in self.reachable_globals:
                self.touch_type(sy.ty)

        self.gen_stmts(self.main_body)
        self.pop_frame(emit_now=True)
        self.emit("return 0;")
        main_lines = list(self.cur_lines)

        if self.used_args:
            self.need_sec("args")
            main_head = "int main(int argc, char **argv) {\n    ak_init_args(argc, argv);\n"
        else:
            main_head = "int main(void) {\n"
        main_code = main_head + "\n".join(main_lines) + "\n}\n"

        # 3. Assemble final C99 file in clean order
        out = []
        posix_incs = {"<unistd.h>", "<sys/socket.h>", "<netinet/in.h>"}
        if self.used_incs & posix_incs:
            out.append("#define _POSIX_C_SOURCE 200809L")
        for h in sorted(self.used_incs):
            out.append(f"#include {h}")
        out.append("")

        # Forward declarations for structs and maps
        for uid in self.used_structs:
            cn = self.struct_cname(uid)
            out.append(f"typedef struct {cn} {cn};")
        for m in self.used_maps:
            out.append(f"typedef struct ak_mh_{m} ak_mh_{m};")
            out.append(f"typedef ak_mh_{m} *ak_map_{m};")
        if self.used_structs or self.used_maps:
            out.append("")

        # Base runtime sections that define types (str)
        type_secs_order = ["str"]
        emitted_secs = set()
        for sn in type_secs_order:
            if sn in self.used_secs:
                out.append(self.secs[sn]["code"].rstrip())
                out.append("")
                emitted_secs.add(sn)

        # Emit slices of non-sum types first, then sums, then slices of sum types
        sum_set = set(self.used_sums)
        for m, el in self.used_slices.items():
            if not (el.k == "sum" and el.a in sum_set):
                out.append(f"typedef struct {{ {self.c_storage_type(el)} *p; int64_t n; int64_t cap; }} ak_sl_{m};")
        for uid in self.used_sums:
            si = self.ck.sums[uid]
            out.append("typedef struct {")
            out.append("    int32_t tag;")
            has_payload = any(vt is not None for _, vt in si.variants)
            if has_payload:
                out.append("    union {")
                for idx, (_, vt) in enumerate(si.variants):
                    if vt is not None:
                        out.append(f"        {self.c_decl(vt, f'v{idx}')};")
                out.append("    } u;")
            out.append(f"}} {si.cname};")
        for m, el in self.used_slices.items():
            if el.k == "sum" and el.a in sum_set:
                out.append(f"typedef struct {{ {self.c_storage_type(el)} *p; int64_t n; int64_t cap; }} ak_sl_{m};")

        # Struct bodies
        for uid in self.used_structs:
            st = self.ck.structs[uid]
            out.append(f"struct {st.cname} {{")
            if not st.fields:
                out.append("    uint8_t _empty;")
            else:
                for fn, ft in st.fields.items():
                    out.append(f"    {self.c_decl(ft, fn)};")
            out.append("};")

        # Result structs
        for m, inner in self.used_res.items():
            if inner == VOID:
                out.append(f"typedef struct {{ int32_t err; }} ak_res_{m};")
            else:
                out.append(f"typedef struct {{ int32_t err; {self.c_type(inner)} v; }} ak_res_{m};")
        out.append("")

        # Remaining runtime sections in dependency order
        for sn in self._topo_secs():
            if sn not in emitted_secs:
                out.append(self.secs[sn]["code"].rstrip())
                out.append("")
                emitted_secs.add(sn)

        # Native map[K]V runtime helpers (only for actually used (K, V) pairs)
        for m, (kt, vt) in self.used_maps.items():
            out.append(self._emit_map_impl(m, kt, vt))

        # Dynamic push helpers (only for actually used slice types)
        for m, sl_ty in self.used_pushes.items():
            out.append(self._emit_push_impl(m, sl_ty))

        # Default sort comparators (only for actually sorted element types)
        for m, el in self.used_def_sorts.items():
            out.append(self._emit_def_sort_impl(m, el))

        # Extern "C" declarations (only actually called)
        if self.used_externs:
            for ex in self.used_externs:
                rt = self.c_extern_type(ex.ret)
                ps = ", ".join(self.c_extern_type(t) for t in ex.ptys) if ex.ptys else "void"
                out.append(f"extern {rt} {ex.name}({ps});")
            out.append("")

        # Globals (only reachable)
        emitted_g = False
        for sy in self.ck.globals.values():
            if self.reachable_globals is None or sy.name in self.reachable_globals:
                out.append(f"static {self.c_decl(sy.ty, sy.cname)};")
                emitted_g = True
        if emitted_g:
            out.append("")

        # Function forward prototypes
        if fn_protos:
            out.extend(fn_protos)
            out.append("")

        # Custom sort comparators (after fn_protos since they call user comparators)
        for (m, cname), (el, inst) in self.used_cmp_sorts.items():
            out.append(self._emit_cmp_sort_impl(m, el, inst))

        # Function bodies
        out.extend(fn_bodies)

        # Main
        out.append(main_code)
        return "\n".join(out)

    def _emit_map_impl(self, m, kt, vt):
        kc = self.c_type(kt)
        vc = self.c_type(vt)
        vz = self.c_zero(vt)
        if is_bytes(kt):
            h_expr = lambda x: f"ak_hash_str({x})"
            eq_expr = lambda a, b: f"ak_str_eq({a}, {b})"
        else:
            h_expr = lambda x: f"ak_hash_u64((uint64_t)({x}))"
            eq_expr = lambda a, b: f"(({a}) == ({b}))"
        return (
            f"typedef struct {{ {kc} k; {vc} v; }} ak_me_{m};\n"
            f"struct ak_mh_{m} {{ ak_me_{m} *ent; int64_t *idx; int64_t len; int64_t cap; int64_t mask; }};\n"
            f"static inline ak_map_{m} ak_map_{m}_new(ak_arena *ar) {{\n"
            f"    return (ak_map_{m})ak_alloc(ar, sizeof(ak_mh_{m}));\n"
            f"}}\n"
            f"static inline void ak_map_{m}_rehash(ak_map_{m} mp, int64_t nmask) {{\n"
            f"    int64_t *nidx = (int64_t *)ak_alloc(ak_amb, (size_t)(nmask + 1) * sizeof(int64_t));\n"
            f"    for (int64_t i = 0; i < mp->len; i++) {{\n"
            f"        uint64_t h = {h_expr('mp->ent[i].k')};\n"
            f"        int64_t p = (int64_t)(h & (uint64_t)nmask);\n"
            f"        while (nidx[p] != 0) p = (p + 1) & nmask;\n"
            f"        nidx[p] = i + 1;\n"
            f"    }}\n"
            f"    mp->idx = nidx;\n"
            f"    mp->mask = nmask;\n"
            f"}}\n"
            f"static inline bool ak_map_{m}_has(ak_map_{m} mp, {kc} k) {{\n"
            f"    if (!mp || !mp->idx || mp->len == 0) return false;\n"
            f"    uint64_t h = {h_expr('k')};\n"
            f"    int64_t p = (int64_t)(h & (uint64_t)mp->mask);\n"
            f"    while (mp->idx[p] != 0) {{\n"
            f"        int64_t ei = mp->idx[p] - 1;\n"
            f"        if ({eq_expr('mp->ent[ei].k', 'k')}) return true;\n"
            f"        p = (p + 1) & mp->mask;\n"
            f"    }}\n"
            f"    return false;\n"
            f"}}\n"
            f"static inline {vc} ak_map_{m}_get(ak_map_{m} mp, {kc} k) {{\n"
            f"    if (!mp || !mp->idx || mp->len == 0) return {vz};\n"
            f"    uint64_t h = {h_expr('k')};\n"
            f"    int64_t p = (int64_t)(h & (uint64_t)mp->mask);\n"
            f"    while (mp->idx[p] != 0) {{\n"
            f"        int64_t ei = mp->idx[p] - 1;\n"
            f"        if ({eq_expr('mp->ent[ei].k', 'k')}) return mp->ent[ei].v;\n"
            f"        p = (p + 1) & mp->mask;\n"
            f"    }}\n"
            f"    return {vz};\n"
            f"}}\n"
            f"static inline {vc} *ak_map_{m}_slot(ak_map_{m} *mpp, {kc} k) {{\n"
            f"    ak_map_{m} mp = *mpp;\n"
            f"    if (!mp) {{ mp = ak_map_{m}_new(ak_amb); *mpp = mp; }}\n"
            f"    if (!mp->idx) ak_map_{m}_rehash(mp, 15);\n"
            f"    uint64_t h = {h_expr('k')};\n"
            f"    int64_t p = (int64_t)(h & (uint64_t)mp->mask);\n"
            f"    while (mp->idx[p] != 0) {{\n"
            f"        int64_t ei = mp->idx[p] - 1;\n"
            f"        if ({eq_expr('mp->ent[ei].k', 'k')}) return &mp->ent[ei].v;\n"
            f"        p = (p + 1) & mp->mask;\n"
            f"    }}\n"
            f"    if ((mp->len + 1) * 2 > mp->mask + 1) {{\n"
            f"        ak_map_{m}_rehash(mp, (mp->mask + 1) * 2 - 1);\n"
            f"        p = (int64_t)(h & (uint64_t)mp->mask);\n"
            f"        while (mp->idx[p] != 0) p = (p + 1) & mp->mask;\n"
            f"    }}\n"
            f"    if (mp->len >= mp->cap) {{\n"
            f"        int64_t ncap = mp->cap ? mp->cap * 2 : 8;\n"
            f"        ak_me_{m} *ne = (ak_me_{m} *)ak_alloc(ak_amb, (size_t)ncap * sizeof(ak_me_{m}));\n"
            f"        if (mp->len > 0) memcpy(ne, mp->ent, (size_t)mp->len * sizeof(ak_me_{m}));\n"
            f"        mp->ent = ne;\n"
            f"        mp->cap = ncap;\n"
            f"    }}\n"
            f"    int64_t idx = mp->len++;\n"
            f"    mp->ent[idx].k = k;\n"
            f"    mp->ent[idx].v = {vz};\n"
            f"    mp->idx[p] = idx + 1;\n"
            f"    return &mp->ent[idx].v;\n"
            f"}}\n"
        )

    def _emit_push_impl(self, m, sl_ty):
        if is_bytes(sl_ty):
            return (
                "static inline void ak_push_bytes(ak_str *s, uint8_t v) {\n"
                "    if (s->n >= s->cap) {\n"
                "        int64_t ncap = s->cap ? s->cap * 2 : 16;\n"
                "        if (ncap <= s->n) ncap = s->n + 16;\n"
                "        uint8_t *np = (uint8_t *)ak_alloc(ak_amb, (size_t)ncap + 1);\n"
                "        if (s->n > 0) memcpy(np, s->p, (size_t)s->n);\n"
                "        s->p = np;\n"
                "        s->cap = ncap;\n"
                "    }\n"
                "    s->p[s->n++] = v;\n"
                "    s->p[s->n] = 0;\n"
                "}\n"
            )
        el = sl_ty.a
        sct = self.c_type(sl_ty)
        st = self.c_storage_type(el)
        return (
            f"static inline void ak_push_{m}({sct} *s, {st} v) {{\n"
            f"    if (s->n >= s->cap) {{\n"
            f"        int64_t ncap = s->cap ? s->cap * 2 : 16;\n"
            f"        if (ncap <= s->n) ncap = s->n + 16;\n"
            f"        {st} *np = ({st} *)ak_alloc(ak_amb, (size_t)ncap * sizeof({st}));\n"
            f"        if (s->n > 0) memcpy(np, s->p, (size_t)s->n * sizeof({st}));\n"
            f"        s->p = np;\n"
            f"        s->cap = ncap;\n"
            f"    }}\n"
            f"    s->p[s->n++] = v;\n"
            f"}}\n"
        )

    def _emit_def_sort_impl(self, m, el):
        if is_bytes(el):
            return (
                f"static int ak_scmp_{m}(const void *a, const void *b) {{\n"
                f"    return ak_str_cmp(*(const ak_str *)a, *(const ak_str *)b);\n"
                f"}}\n"
            )
        ct = self.c_type(el)
        return (
            f"static int ak_scmp_{m}(const void *a, const void *b) {{\n"
            f"    {ct} x = *(const {ct} *)a;\n"
            f"    {ct} y = *(const {ct} *)b;\n"
            f"    return (x > y) - (x < y);\n"
            f"}}\n"
        )

    def _emit_cmp_sort_impl(self, m, el, inst):
        fname = f"ak_ccmp_{m}_{inst.cname}"
        if el.k == "struct":
            st = self.c_storage_type(el)
            unpack = f"    {st} *x = ({st} *)a;\n    {st} *y = ({st} *)b;\n"
        else:
            ct = self.c_type(el)
            unpack = f"    {ct} x = *(const {ct} *)a;\n    {ct} y = *(const {ct} *)b;\n"
        if inst.ret == BOOL:
            body = (
                f"    if ({inst.cname}(x, y)) return -1;\n"
                f"    if ({inst.cname}(y, x)) return 1;\n"
                f"    return 0;\n"
            )
        else:
            body = (
                f"    int64_t r = (int64_t){inst.cname}(x, y);\n"
                f"    return (r > 0) - (r < 0);\n"
            )
        return f"static int {fname}(const void *a, const void *b) {{\n{unpack}{body}}}\n"

    def _topo_secs(self):
        order = []
        vis = set()

        def visit(n):
            if n in vis or n not in self.used_secs:
                return
            vis.add(n)
            sec = self.secs.get(n)
            if sec:
                for d in sec["deps"]:
                    visit(d)
                order.append(n)

        for n in sorted(self.used_secs):
            visit(n)
        return order

    def _ends_with_terminator(self, stmts):
        if not stmts:
            return False
        last = stmts[-1]
        if isinstance(last, (A.Ret, A.ErrS)):
            return True
        if isinstance(last, A.ExprS) and last.tail:
            return True
        if isinstance(last, A.For) and last.it is None:
            # Bare infinite `for` loop without break never falls through; check for break
            if not self._has_top_break(last.body):
                return True
        return False

    def _has_top_break(self, stmts):
        for s in stmts:
            if isinstance(s, A.Break):
                return True
            if isinstance(s, A.If):
                if any(self._has_top_break(b) for b in s.bodies) or (s.els and self._has_top_break(s.els)):
                    return True
            elif isinstance(s, A.ScopeS):
                if self._has_top_break(s.body):
                    return True
            elif isinstance(s, A.ElseBlock):
                if self._has_top_break(s.body):
                    return True
            elif isinstance(s, A.MatchS):
                for a in s.m.arms:
                    if isinstance(a.body, A.Break):
                        return True
                if s.m.els and isinstance(s.m.els, A.Break):
                    return True
        return False

    # ---- value conversion / decay / truthiness
    def to_slice(self, expr_c, ty):
        """Convert array expression to slice if needed."""
        if ty.k == "array":
            sct = self.need_slice(ty.a)
            return f"({sct}){{{expr_c}, {ty.n}, 0}}"
        return expr_c

    def coerce(self, expr_c, src_ty, dst_ty):
        if dst_ty is None or src_ty is None or src_ty == dst_ty:
            return expr_c
        if src_ty == NIL:
            return self.c_zero(dst_ty)
        if dst_ty.k == "slice" or dst_ty == STR:
            if src_ty.k == "array":
                return self.to_slice(expr_c, src_ty)
            return expr_c
        if is_int(dst_ty) and (is_int(src_ty) or src_ty == BOOL):
            return f"({self.c_type(dst_ty)})({expr_c})"
        if dst_ty == REAL and is_num(src_ty):
            return f"(double)({expr_c})"
        return expr_c

    def truthy_c(self, expr_c, ty):
        if ty is None or ty == BOOL:
            return expr_c
        if is_num(ty):
            return f"(({expr_c}) != 0)"
        if is_bytes(ty) or ty.k == "slice":
            return f"(({expr_c}).n != 0)"
        if ty.k in ("ptr", "struct"):
            return f"(({expr_c}) != NULL)"
        if ty.k == "map":
            return f"(({expr_c}) != NULL && ({expr_c})->len != 0)"
        if ty.k == "array":
            return "true" if ty.n > 0 else "false"
        return expr_c

    def _pending_cleanups(self):
        for fr in reversed(self.cleanups):
            if fr["items"]:
                return True
            if fr["kind"] == "fn":
                break
        return False

    def emit_return_val(self, val_c, val_ty):
        # Build the returned C expression first; if cleanups (scope arenas, finally) will run
        # before the return, evaluate it into a temporary BEFORE they run, so that
        # `ret p.field` inside a scope reads the arena before it is released.
        if self.cur_inst is None:
            expr = f"(int)({self.coerce(val_c, val_ty, INT)})"
            ret_c = "int"
        else:
            ret_c = self.cur_ret_c()
            if self.cur_inst.fallible:
                if self.cur_inst.ret == VOID:
                    expr = f"({ret_c}){{0}}"
                else:
                    expr = f"({ret_c}){{0, {self.coerce(val_c, val_ty, self.cur_inst.ret)}}}"
            elif self.cur_inst.ret == VOID:
                expr = None
            else:
                expr = self.coerce(val_c, val_ty, self.cur_inst.ret)
        if expr is not None and self._pending_cleanups():
            tmp = self.tmp("_rv")
            self.emit(f"{ret_c} {tmp} = {expr};")
            expr = tmp
        self.emit_cleanups_until("fn")
        self.emit(f"return {expr};" if expr is not None else "return;")

    def emit_return_err(self, code_c="1"):
        self.emit_cleanups_until("fn")
        if self.cur_inst is None:
            self.emit(f"return (int)({code_c});")
            return
        ret_c = self.cur_ret_c()
        if self.cur_inst.ret == VOID:
            self.emit(f"return ({ret_c}){{{code_c}}};")
        else:
            self.emit(f"return ({ret_c}){{{code_c}, {self.c_zero(self.cur_inst.ret)}}};")

    def emit_bounds_fail(self, msg):
        if self.oob_stack:
            self.emit(f"goto {self.oob_stack[-1]};")
        else:
            self.need_sec("trap")
            self.emit(f'ak_trap("{msg}");')

    # ---- statements
    def gen_stmts(self, stmts):
        for s in stmts:
            self.gen_stmt(s)

    def gen_stmt(self, s):
        getattr(self, "s_" + type(s).__name__)(s)

    def s_ExprS(self, s):
        if s.tail and self.cur_inst is not None and (self.cur_inst.ret != VOID or self.cur_inst.fallible):
            v = self.gen_expr(s.e)
            self.emit_return_val(v, s.e.ty)
            return
        v = self.gen_expr(s.e)
        if s.e.ty != VOID and v:
            self.emit(f"(void)({v});")

    def s_Ret(self, s):
        if s.vals:
            v = self.gen_expr(s.vals[0])
            self.emit_return_val(v, s.vals[0].ty)
        else:
            self.emit_cleanups_until("fn")
            if self.cur_inst is None:
                self.emit("return 0;")
            elif self.cur_inst.fallible:
                self.emit(f"return ({self.cur_ret_c()}){{0}};")
            else:
                self.emit("return;")

    def s_ErrS(self, s):
        if s.val is None:
            self.emit_return_err("1")
        elif s.val.ty == STR or is_bytes(s.val.ty):
            v = self.gen_expr(s.val)
            self.need_sec("eprint_str")
            self.emit(f"ak_eprint_str({v});")
            self.emit_return_err("1")
        else:
            v = self.gen_expr(s.val)
            code = self.tmp("_ec")
            self.emit(f"int32_t {code} = (int32_t)({v});")
            self.emit_return_err(f"({code} ? {code} : 1)")

    def s_Break(self, s):
        self.emit_cleanups_until("loop")
        self.emit("break;")

    def s_Continue(self, s):
        self.emit_cleanups_until("loop")
        self.emit("continue;")

    def s_Finally(self, s):
        self.add_cleanup(("stmt", s.stmt))

    def s_DeclZero(self, s):
        if s.init is not None:
            v = self.gen_expr(s.init)
            sy = s.syms[0]
            val = self.coerce(v, s.init.ty, sy.ty)
            if sy.ty.k == "array":
                # C arrays cannot be assigned or initialised from a pointer: copy the elements.
                if sy.kind != "global":
                    self.emit(f"{self.c_decl(sy.ty, sy.cname)};")
                self.emit(f"memcpy({sy.cname}, {val}, sizeof({sy.cname}));")
                if sy.kind != "global" and not sy.used:
                    self.emit(f"(void){sy.cname};")
            elif sy.kind == "global":
                self.emit(f"{sy.cname} = {val};")
            else:
                self.emit(f"{self.c_decl(sy.ty, sy.cname)} = {val};")
                if not sy.used:
                    self.emit(f"(void){sy.cname};")
        else:
            for sy in s.syms:
                if sy.kind == "global":
                    continue  # static globals are already zero-initialized
                if sy.ty.k == "map":
                    m = f"{self.mangle(sy.ty.a)}_{self.mangle(sy.ty.n)}"
                    mt = self.c_type(sy.ty)
                    self.emit(f"{mt} {sy.cname} = ak_map_{m}_new(ak_amb);")
                else:
                    self.emit(f"{self.c_decl(sy.ty, sy.cname, init_zero=True)};")
                if not sy.used and not sy.assigned:
                    self.emit(f"(void){sy.cname};")

    def s_IncDec(self, s):
        op = s.op
        tg = s.target
        t = tg.ty
        if is_bytes(t) or t.k == "slice":
            if self._is_map_index(tg):
                pv = self.gen_map_slot_ptr(tg)
                lv = f"(*{pv})"
            else:
                lv = self.gen_lvalue(tg)
            if op == "++":
                if not self.no_bounds or self.oob_stack:
                    self.emit(f"if (({lv}).n <= 0) {{")
                    self.indent += 1
                    self.emit_bounds_fail("out of bounds")
                    self.indent -= 1
                    self.emit("}")
                self.emit(f"({lv}).p++; ({lv}).n--; if (({lv}).cap > 0) ({lv}).cap--;")
            else:
                self.emit(f"({lv}).p--; ({lv}).n++; ({lv}).cap = 0;")
        else:
            if self._is_map_index(tg):
                pv = self.gen_map_slot_ptr(tg)
                self.emit(f"(*{pv}){op};")
            else:
                lv = self.gen_lvalue(tg)
                self.emit(f"({lv}){op};")

    def _is_map_index(self, e):
        return isinstance(e, A.Index) and e.e.ty is not None and e.e.ty.k == "map"

    def gen_map_slot_ptr(self, e):
        """Return a temp C variable name holding V* from ak_map_..._slot(&m, k), evaluated once."""
        mt = e.e.ty
        self.c_type(mt)
        m = f"{self.mangle(mt.a)}_{self.mangle(mt.n)}"
        kv = self.coerce(self.gen_expr(e.i), e.i.ty, mt.a)
        if isinstance(e.e, (A.Name, A.Field, A.Index)) or (isinstance(e.e, A.Unary) and e.e.op == "*"):
            mlv = self.gen_lvalue(e.e)
            mptr = f"&({mlv})"
        else:
            mv = self.tmp("_mv")
            self.emit(f"{self.c_type(mt)} {mv} = {self.gen_expr(e.e)};")
            mptr = f"&{mv}"
        pv = self.tmp("_mp")
        self.emit(f"{self.c_type(mt.n)} *{pv} = ak_map_{m}_slot({mptr}, {kv});")
        return pv

    def s_Assign(self, s):
        op = s.op
        if op == "or=":
            # Short-circuiting: evaluate rhs only if target is falsy
            for tg, val_e in zip(s.targets, s.values):
                if self._is_map_index(tg):
                    ptr_v = self.gen_map_slot_ptr(tg)
                else:
                    lv = self.gen_lvalue(tg)
                    ptr_v = self.tmp("_lp")
                    self.emit(f"{self.c_type(tg.ty)} *{ptr_v} = &({lv});")
                self.emit(f"if (!{self.truthy_c(f'(*{ptr_v})', tg.ty)}) {{")
                self.indent += 1
                rv = self.gen_expr(val_e)
                self.emit(f"*{ptr_v} = {self.coerce(rv, val_e.ty, tg.ty)};")
                self.indent -= 1
                self.emit("}")
            return

        # Evaluate all RHS values first (supports `a, b = b, a`)
        rvals = []
        for val_e in s.values:
            rv = self.gen_expr(val_e)
            if len(s.targets) > 1:
                tv = self.tmp("_rv")
                rt = decay(val_e.ty)
                self.emit(f"{self.c_type(rt)} {tv} = {self.coerce(rv, val_e.ty, rt)};")
                rvals.append((tv, rt))
            else:
                rvals.append((rv, val_e.ty))

        for tg, (rv, rt), decl_sym in zip(s.targets, rvals, s.decl):
            if decl_sym is not None:
                val = self.coerce(rv, rt, decl_sym.ty)
                if decl_sym.kind == "global":
                    self.emit(f"{decl_sym.cname} = {val};")
                else:
                    self.emit(f"{self.c_decl(decl_sym.ty, decl_sym.cname)} = {val};")
                    if not decl_sym.used and not decl_sym.assigned:
                        self.emit(f"(void){decl_sym.cname};")
                continue

            if op == "=":
                # Special case: assigning to struct-valued Call (`find(m, k) = o`) or struct-slice Index (`a[i] = o`) or alias loop var
                if isinstance(tg, A.Call) and tg.ty.k == "struct":
                    dst = self.gen_expr(tg)
                    cn = self.struct_cname(tg.ty.a)
                    if rt == NIL:
                        self.emit(f"*{dst} = ({cn}){{0}};")
                    else:
                        self.emit(f"*{dst} = *({rv});")
                    continue
                if isinstance(tg, A.Index) and not self._is_map_index(tg) and tg.ty.k == "struct":
                    elem_lv = self.gen_index_storage(tg)
                    cn = self.struct_cname(tg.ty.a)
                    if rt == NIL:
                        self.emit(f"{elem_lv} = ({cn}){{0}};")
                    else:
                        self.emit(f"{elem_lv} = *({rv});")
                    continue
                if isinstance(tg, A.Name) and tg.sym is not None and tg.sym.alias and tg.ty.k == "struct":
                    cn = self.struct_cname(tg.ty.a)
                    if rt == NIL:
                        self.emit(f"*{tg.sym.cname} = ({cn}){{0}};")
                    else:
                        self.emit(f"*{tg.sym.cname} = *({rv});")
                    continue
                if self._is_map_index(tg):
                    pv = self.gen_map_slot_ptr(tg)
                    self.emit(f"*{pv} = {self.coerce(rv, rt, tg.ty)};")
                    continue
                lv = self.gen_lvalue(tg)
                self.emit(f"{lv} = {self.coerce(rv, rt, tg.ty)};")
            elif op == "+=" and is_bytes(tg.ty):
                self.need_sec("str_cat")
                if self._is_map_index(tg):
                    pv = self.gen_map_slot_ptr(tg)
                    self.emit(f"*{pv} = ak_str_cat(*{pv}, {self.coerce(rv, rt, STR)});")
                else:
                    lv = self.gen_lvalue(tg)
                    self.emit(f"{lv} = ak_str_cat({lv}, {self.coerce(rv, rt, STR)});")
            else:
                bop = op[:-1]
                if self._is_map_index(tg):
                    pv = self.gen_map_slot_ptr(tg)
                    self.emit(f"*{pv} = ({self.c_type(tg.ty)})((*{pv}) {bop} ({rv}));")
                else:
                    lv = self.gen_lvalue(tg)
                    # Cast rhs for narrowing compound ops
                    self.emit(f"{lv} = ({self.c_type(tg.ty)})(({lv}) {bop} ({rv}));")

    def s_If(self, s):
        self._gen_if_chain(s.conds, s.bodies, s.els, 0)

    def _gen_if_chain(self, conds, bodies, els, idx):
        self.emit("{")
        self.indent += 1
        c_val = self.gen_cond(conds[idx])
        self.emit(f"if ({c_val}) {{")
        self.indent += 1
        self.push_frame("block")
        self.gen_stmts(bodies[idx])
        self.pop_frame(emit_now=True)
        self.indent -= 1
        if idx + 1 < len(conds):
            self.emit("} else {")
            self.indent += 1
            self._gen_if_chain(conds, bodies, els, idx + 1)
            self.indent -= 1
            self.emit("}")
        elif els is not None:
            self.emit("} else {")
            self.indent += 1
            self.push_frame("block")
            self.gen_stmts(els)
            self.pop_frame(emit_now=True)
            self.indent -= 1
            self.emit("}")
        else:
            self.emit("}")
        self.indent -= 1
        self.emit("}")

    def gen_cond(self, c):
        if isinstance(c, A.AssignE):
            rv = self.gen_expr(c.value)
            tg = c.target
            if c.declared:
                sy = tg.sym
                val = self.coerce(rv, c.value.ty, sy.ty)
                self.emit(f"{self.c_decl(sy.ty, sy.cname)} = {val};")
                if not sy.used:
                    self.emit(f"(void){sy.cname};")
                return self.truthy_c(sy.cname, sy.ty)
            else:
                lv = self.gen_lvalue(tg)
                self.emit(f"{lv} = {self.coerce(rv, c.value.ty, tg.ty)};")
                return self.truthy_c(lv, tg.ty)
        v = self.gen_expr(c)
        return self.truthy_c(v, c.ty)

    def s_While(self, s):
        self.emit("for (;;) {")
        self.indent += 1
        self.push_frame("loop")
        c_val = self.gen_cond(s.cond)
        self.emit(f"if (!({c_val})) break;")
        self.gen_stmts(s.body)
        self.pop_frame(emit_now=True)
        self.indent -= 1
        self.emit("}")

    def s_For(self, s):
        if s.it is None:
            self.emit("for (;;) {")
            self.indent += 1
            self.push_frame("loop")
            self.gen_stmts(s.body)
            self.pop_frame(emit_now=True)
            self.indent -= 1
            self.emit("}")
            return

        mode = s.mode
        self.emit("{")
        self.indent += 1
        if mode == "count":
            vsym = s.syms[0]
            lim = self.tmp("_n")
            it_v = self.gen_expr(s.it)
            ct = self.c_type(vsym.ty)
            self.emit(f"{ct} {lim} = ({ct})({it_v});")
            self.emit(f"for ({ct} {vsym.cname} = 0; {vsym.cname} < {lim}; {vsym.cname}++) {{")
            self.indent += 1
            if not vsym.used:
                self.emit(f"(void){vsym.cname};")
            self.push_frame("loop")
            self.gen_stmts(s.body)
            self.pop_frame(emit_now=True)
            self.indent -= 1
            self.emit("}")
        elif mode == "range":
            vsym = s.syms[0]
            ct = self.c_type(vsym.ty)
            lo_v = self.gen_expr(s.it.lo)
            hi_v = self.gen_expr(s.it.hi)
            lim = self.tmp("_hi")
            self.emit(f"{ct} {lim} = ({ct})({hi_v});")
            self.emit(f"for ({ct} {vsym.cname} = ({ct})({lo_v}); {vsym.cname} < {lim}; {vsym.cname}++) {{")
            self.indent += 1
            if not vsym.used:
                self.emit(f"(void){vsym.cname};")
            self.push_frame("loop")
            self.gen_stmts(s.body)
            self.pop_frame(emit_now=True)
            self.indent -= 1
            self.emit("}")
        elif mode == "map":
            it_v = self.gen_expr(s.it)
            it_t = s.it.ty
            mp_v = self.tmp("_mp")
            ml_v = self.tmp("_ml")
            mi_v = self.tmp("_mi")
            self.emit(f"{self.c_type(it_t)} {mp_v} = {it_v};")
            self.emit(f"int64_t {ml_v} = {mp_v} ? {mp_v}->len : 0;")
            self.emit(f"for (int64_t {mi_v} = 0; {mi_v} < {ml_v}; {mi_v}++) {{")
            self.indent += 1
            ksym = s.syms[0]
            self.emit(f"{self.c_type(ksym.ty)} {ksym.cname} = {mp_v}->ent[{mi_v}].k;")
            if not ksym.used:
                self.emit(f"(void){ksym.cname};")
            if len(s.syms) == 2:
                vsym = s.syms[1]
                if vsym.alias and vsym.ty.k != "struct":
                    self.emit(f"{self.c_type(vsym.ty)} *{vsym.cname} = &{mp_v}->ent[{mi_v}].v;")
                else:
                    self.emit(f"{self.c_type(vsym.ty)} {vsym.cname} = {mp_v}->ent[{mi_v}].v;")
                if not vsym.used and not vsym.assigned:
                    self.emit(f"(void){vsym.cname};")
            self.push_frame("loop")
            self.gen_stmts(s.body)
            self.pop_frame(emit_now=True)
            self.indent -= 1
            self.emit("}")
        else:
            # slice / array / str
            it_v = self.gen_expr(s.it)
            it_t = s.it.ty
            sl_v = self.tmp("_sl")
            if it_t.k == "array":
                sl_t = mk_slice(it_t.a)
                self.emit(f"{self.c_type(sl_t)} {sl_v} = {self.to_slice(it_v, it_t)};")
            else:
                self.emit(f"{self.c_type(it_t)} {sl_v} = {it_v};")
            idx_v = s.syms[0].cname if len(s.syms) == 2 else self.tmp("_i")
            vsym = s.syms[-1]
            self.emit(f"for (int64_t {idx_v} = 0; {idx_v} < {sl_v}.n; {idx_v}++) {{")
            self.indent += 1
            if len(s.syms) == 2 and not s.syms[0].used:
                self.emit(f"(void){idx_v};")
            if vsym.ty.k == "struct":
                self.emit(f"{self.c_type(vsym.ty)} {vsym.cname} = &{sl_v}.p[{idx_v}];")
            elif vsym.alias:
                self.emit(f"{self.c_type(vsym.ty)} *{vsym.cname} = &{sl_v}.p[{idx_v}];")
            else:
                self.emit(f"{self.c_type(vsym.ty)} {vsym.cname} = {sl_v}.p[{idx_v}];")
            if not vsym.used and not vsym.assigned:
                self.emit(f"(void){vsym.cname};")
            self.push_frame("loop")
            self.gen_stmts(s.body)
            self.pop_frame(emit_now=True)
            self.indent -= 1
            self.emit("}")
        self.indent -= 1
        self.emit("}")

    def s_ScopeS(self, s):
        self.need_sec("arena_free")
        self.emit("{")
        self.indent += 1
        self.push_frame("block")
        if s.name is not None:
            av = s.sym.cname
            self.emit(f"ak_arena {av} = {{0}};")
            self.add_cleanup(("arena", av))
        else:
            av = self.tmp("_ar")
            pv = self.tmp("_prev_amb")
            self.emit(f"ak_arena {av} = {{0}};")
            self.emit(f"ak_arena *{pv} = ak_amb;")
            self.emit(f"ak_amb = &{av};")
            self.add_cleanup(("amb", pv, av))
        self.gen_stmts(s.body)
        self.pop_frame(emit_now=True)
        self.indent -= 1
        self.emit("}")

    def s_ElseBlock(self, s):
        r = self.gen_expr(s.e)
        rv = self.tmp("_eb")
        self.emit(f"{self.c_type(s.e.ty)} {rv} = {r};")
        self.emit(f"if ({rv}.err) {{")
        self.indent += 1
        self.push_frame("block")
        self.gen_stmts(s.body)
        self.pop_frame(emit_now=True)
        self.indent -= 1
        self.emit("}")

    def s_MatchS(self, s):
        self._gen_match(s.m, dst_var=None)

    def _gen_match(self, m, dst_var):
        sub_v = self.gen_expr(m.subject)
        st = m.subject.ty
        sv = self.tmp("_ms")
        self.emit(f"{self.c_type(st)} {sv} = {sub_v};")

        if st.k == "sum":
            self.emit(f"switch ({sv}.tag) {{")
            for arm in m.arms:
                idx = arm.variant
                self.emit(f"case {idx}: {{")
                self.indent += 1
                self.push_frame("block")
                if arm.sym is not None:
                    self.emit(f"{self.c_type(arm.sym.ty)} {arm.sym.cname} = {sv}.u.v{idx};")
                    if not arm.sym.used:
                        self.emit(f"(void){arm.sym.cname};")
                self._gen_match_arm_body(arm.body, dst_var, m.ty)
                self.pop_frame(emit_now=True)
                self.emit("break;")
                self.indent -= 1
                self.emit("}")
            if m.els is not None:
                self.emit("default: {")
                self.indent += 1
                self.push_frame("block")
                self._gen_match_arm_body(m.els, dst_var, m.ty)
                self.pop_frame(emit_now=True)
                self.emit("break;")
                self.indent -= 1
                self.emit("}")
            self.emit("}")
            return

        # Value match (int / byte / bool / str)
        first = True
        for arm in m.arms:
            pv = self.gen_expr(arm.pat)
            if is_bytes(st):
                self.need_sec("str_eq")
                cmp_c = f"ak_str_eq({sv}, {self.coerce(pv, arm.pat.ty, STR)})"
            elif is_num(st) and is_num(arm.pat.ty):
                ct = self.c_type(arith(st, arm.pat.ty))
                cmp_c = f"(({ct})({sv}) == ({ct})({pv}))"
            else:
                cmp_c = f"(({sv}) == ({pv}))"
            kw = "if" if first else "} else if"
            first = False
            self.emit(f"{kw} ({cmp_c}) {{")
            self.indent += 1
            self.push_frame("block")
            self._gen_match_arm_body(arm.body, dst_var, m.ty)
            self.pop_frame(emit_now=True)
            self.indent -= 1
        if m.els is not None:
            if not first:
                self.emit("} else {")
                self.indent += 1
            self.push_frame("block")
            self._gen_match_arm_body(m.els, dst_var, m.ty)
            self.pop_frame(emit_now=True)
            if not first:
                self.indent -= 1
                self.emit("}")
        elif not first:
            self.emit("}")

    def _gen_match_arm_body(self, body, dst_var, res_ty):
        if dst_var is not None:
            v = self.gen_expr(body.e)
            self.emit(f"{dst_var} = {self.coerce(v, body.e.ty, res_ty)};")
        else:
            self.gen_stmt(body)

    # ---- lvalues
    def gen_lvalue(self, e):
        if isinstance(e, A.Name):
            sy = e.sym
            if sy.kind == "core":
                if sy.name == "args":
                    self.used_args = True
                return sy.cname
            if sy.alias and sy.ty.k != "struct":
                return f"(*{sy.cname})"
            return sy.cname
        if isinstance(e, A.Field):
            base = self.gen_expr(e.e)
            return f"({base})->{e.name}"
        if isinstance(e, A.Index):
            if self._is_map_index(e):
                pv = self.gen_map_slot_ptr(e)
                return f"(*{pv})"
            return self.gen_index_storage(e)
        if isinstance(e, A.Unary) and e.op == "*":
            base = self.gen_expr(e.e)
            bt = e.e.ty
            if is_bytes(bt) or bt.k == "slice":
                if not self.no_bounds or self.oob_stack:
                    bv = self.tmp("_b")
                    self.emit(f"{self.c_type(bt)} {bv} = {base};")
                    self.emit(f"if ({bv}.n <= 0) {{")
                    self.indent += 1
                    self.emit_bounds_fail("empty slice deref")
                    self.indent -= 1
                    self.emit("}")
                    base = bv
                return f"({base}).p[0]"
            return f"(*({base}))"
        return self.gen_expr(e)

    def gen_index_storage(self, e):
        """Emit bounds check for e = base[idx] and return C lvalue for the stored element."""
        base = self.gen_expr(e.e)
        idx = self.gen_expr(e.i)
        bt = e.e.ty
        iv = self.tmp("_idx")
        self.emit(f"int64_t {iv} = (int64_t)({idx});")
        if bt.k == "array":
            if (not e.safe and not self.no_bounds) or self.oob_stack:
                self.emit(f"if ((uint64_t){iv} >= (uint64_t){bt.n}) {{")
                self.indent += 1
                self.emit_bounds_fail("index out of bounds")
                self.indent -= 1
                self.emit("}")
            return f"({base})[{iv}]"
        # slice or str
        bv = base if isinstance(e.e, A.Name) else self.tmp("_sl")
        if bv != base:
            self.emit(f"{self.c_type(bt)} {bv} = {base};")
        if (not e.safe and not self.no_bounds) or self.oob_stack:
            self.emit(f"if ((uint64_t){iv} >= (uint64_t){bv}.n) {{")
            self.indent += 1
            self.emit_bounds_fail("index out of bounds")
            self.indent -= 1
            self.emit("}")
        return f"{bv}.p[{iv}]"

    # ---- expressions
    def gen_expr(self, e):
        return getattr(self, "x_" + type(e).__name__)(e)

    def x_Num(self, e):
        v = e.val
        t = e.ty
        if t == ULONG or v >= 2 ** 63:
            return f"{v}ULL"
        if t == UINT:
            return f"{v}U"
        if t == LONG or v >= 2 ** 31:
            return f"{v}LL"
        return str(v)

    def x_Real(self, e):
        s = repr(float(e.val))
        if "." not in s and "e" not in s and "E" not in s:
            s += ".0"
        return s

    def x_Char(self, e):
        return f"(uint8_t){e.val}"

    def x_Bool(self, e):
        return "true" if e.val else "false"

    def x_Nil(self, e):
        return "NULL"

    def x_Str(self, e):
        self.need_sec("str")
        # Plain literal without interpolation -> zero allocation!
        if all(isinstance(p, bytes) for p in e.parts):
            raw = b"".join(e.parts)
            return f"(ak_str){{(uint8_t *){c_bytes_lit(raw)}, {len(raw)}, 0}}"
        # Interpolated string -> build with ak_sbuf in ambient arena
        self.need_sec("sb")
        sb = self.tmp("_sb")
        self.emit(f"ak_sbuf {sb} = {{0, 0, 0}};")
        for p in e.parts:
            if isinstance(p, bytes):
                if p:
                    self.emit(f"ak_sb_bytes(&{sb}, {c_bytes_lit(p)}, {len(p)});")
            else:
                ex, fmt = p
                v = self.gen_expr(ex)
                t = ex.ty
                if is_bytes(t):
                    self.need_sec("sb_str")
                    self.emit(f"ak_sb_str(&{sb}, {v});")
                elif t == BOOL:
                    self.need_sec("sb_bool")
                    self.emit(f"ak_sb_bool(&{sb}, {v});")
                elif t == REAL:
                    self.need_sec("sb_real")
                    cfmt = self._real_fmt(fmt)
                    self.emit(f'ak_sb_real(&{sb}, (double)({v}), "{cfmt}");')
                elif t in (UINT, ULONG):
                    self.need_sec("sb_u64")
                    self.emit(f"ak_sb_u64(&{sb}, (uint64_t)({v}));")
                else:
                    self.need_sec("sb_i64")
                    self.emit(f"ak_sb_i64(&{sb}, (int64_t)({v}));")
        res_v = self.tmp("_s")
        self.emit(f"ak_str {res_v} = ak_sb_end(&{sb});")
        return res_v

    def _real_fmt(self, fmt):
        if not fmt:
            return "%g"
        if fmt[-1].isalpha():
            return "%" + fmt
        return "%" + fmt + "f"

    def x_Name(self, e):
        sy = e.sym
        if sy.kind == "core":
            if sy.name == "args":
                self.used_args = True
            return sy.cname
        if sy.alias and sy.ty.k != "struct":
            return f"(*{sy.cname})"
        return sy.cname

    def x_Unary(self, e):
        op = e.op
        if op == "-":
            v = self.gen_expr(e.e)
            if e.ty == REAL:
                return f"(-(double)({v}))"
            return f"(-({self.c_type(e.ty)})({v}))"
        if op == "&":
            if e.e.ty.k == "struct":
                return self.gen_expr(e.e)
            lv = self.gen_lvalue(e.e)
            return f"(&({lv}))"
        if op == "*":
            bt = e.e.ty
            v = self.gen_expr(e.e)
            if is_bytes(bt) or bt.k == "slice":
                bv = v if isinstance(e.e, A.Name) else self.tmp("_sl")
                if bv != v:
                    self.emit(f"{self.c_type(bt)} {bv} = {v};")
                if not self.no_bounds or self.oob_stack:
                    self.emit(f"if ({bv}.n <= 0) {{")
                    self.indent += 1
                    self.emit_bounds_fail("empty slice deref")
                    self.indent -= 1
                    self.emit("}")
                if e.ty.k == "struct":
                    return f"(&{bv}.p[0])"
                return f"{bv}.p[0]"
            if bt.k == "struct":
                return v
            return f"(*({v}))"
        return self.gen_expr(e.e)

    def x_Not(self, e):
        v = self.gen_expr(e.e)
        return f"(!{self.truthy_c(v, e.e.ty)})"

    def x_Bin(self, e):
        op = e.op
        if op == "and":
            tv = self.tmp("_and")
            lv = self.gen_expr(e.l)
            self.emit(f"bool {tv} = false;")
            self.emit(f"if ({self.truthy_c(lv, e.l.ty)}) {{")
            self.indent += 1
            rv = self.gen_expr(e.r)
            self.emit(f"{tv} = {self.truthy_c(rv, e.r.ty)};")
            self.indent -= 1
            self.emit("}")
            return tv
        if op == "or":
            tv = self.tmp("_or")
            lv = self.gen_expr(e.l)
            self.emit(f"bool {tv} = true;")
            self.emit(f"if (!{self.truthy_c(lv, e.l.ty)}) {{")
            self.indent += 1
            rv = self.gen_expr(e.r)
            self.emit(f"{tv} = {self.truthy_c(rv, e.r.ty)};")
            self.indent -= 1
            self.emit("}")
            return tv
        if op == "in":
            return self._gen_in(e)

        lv = self.gen_expr(e.l)
        rv = self.gen_expr(e.r)
        lt, rt = e.l.ty, e.r.ty

        if op == "+" and is_bytes(lt) and is_bytes(rt):
            self.need_sec("str_cat")
            tv = self.tmp("_cat")
            self.emit(f"ak_str {tv} = ak_str_cat({self.coerce(lv, lt, STR)}, {self.coerce(rv, rt, STR)});")
            return tv

        if op in ("==", "!=", "<", "<=", ">", ">="):
            if is_bytes(lt) and is_bytes(rt):
                if op == "==":
                    self.need_sec("str_eq")
                    return f"ak_str_eq({self.coerce(lv, lt, STR)}, {self.coerce(rv, rt, STR)})"
                if op == "!=":
                    self.need_sec("str_eq")
                    return f"(!ak_str_eq({self.coerce(lv, lt, STR)}, {self.coerce(rv, rt, STR)}))"
                self.need_sec("str_cmp")
                return f"(ak_str_cmp({self.coerce(lv, lt, STR)}, {self.coerce(rv, rt, STR)}) {op} 0)"
            if is_bytes(lt) and rt == NIL:
                return f"(({lv}).n == 0)" if op == "==" else f"(({lv}).n != 0)"
            if (is_num(lt) or lt == BOOL) and (is_num(rt) or rt == BOOL):
                ct = self.c_type(arith(lt, rt))
                return f"(({ct})({lv}) {op} ({ct})({rv}))"
            if lt.k == "slice" and rt == NIL:
                return f"(({lv}).p == NULL)" if op == "==" else f"(({lv}).p != NULL)"
            if rt.k == "slice" and lt == NIL:
                return f"(({rv}).p == NULL)" if op == "==" else f"(({rv}).p != NULL)"
            return f"(({lv}) {op} ({rv}))"

        if op in ("<<", ">>"):
            ct = self.c_type(e.ty)
            return f"(({ct})({lv}) {op} ({rv}))"

        ct = self.c_type(e.ty)
        return f"(({ct})({lv}) {op} ({ct})({rv}))"

    def _gen_in(self, e):
        lv = self.gen_expr(e.l)
        lt = e.l.ty
        if isinstance(e.r, A.Range):
            lo = self.gen_expr(e.r.lo)
            hi = self.gen_expr(e.r.hi)
            ct = self.c_type(arith(lt, e.r.ty.a))
            tv = self.tmp("_x")
            self.emit(f"{ct} {tv} = ({ct})({lv});")
            return f"({tv} >= ({ct})({lo}) && {tv} < ({ct})({hi}))"
        rv = self.gen_expr(e.r)
        rt = e.r.ty
        if rt.k == "map":
            self.c_type(rt)
            m = f"{self.mangle(rt.a)}_{self.mangle(rt.n)}"
            return f"ak_map_{m}_has({rv}, {self.coerce(lv, lt, rt.a)})"
        if is_bytes(rt):
            self.need_sec("str_in")
            return f"ak_byte_in_str((uint8_t)({lv}), {self.coerce(rv, rt, STR)})"
        # General slice/array membership
        sl = self.tmp("_msl")
        if rt.k == "array":
            self.emit(f"{self.c_type(mk_slice(rt.a))} {sl} = {self.to_slice(rv, rt)};")
        else:
            self.emit(f"{self.c_type(rt)} {sl} = {rv};")
        el = elem_of(rt)
        fv = self.tmp("_in")
        iv = self.tmp("_i")
        xv = self.tmp("_x")
        self.emit(f"{self.c_type(lt)} {xv} = {lv};")
        self.emit(f"bool {fv} = false;")
        self.emit(f"for (int64_t {iv} = 0; {iv} < {sl}.n; {iv}++) {{")
        self.indent += 1
        if is_bytes(el):
            self.need_sec("str_eq")
            cond = f"ak_str_eq({sl}.p[{iv}], {self.coerce(xv, lt, STR)})"
        else:
            ct = self.c_type(arith(el, lt)) if is_num(el) and is_num(lt) else self.c_type(el)
            cond = f"(({ct})({sl}.p[{iv}]) == ({ct})({xv}))"
        self.emit(f"if ({cond}) {{ {fv} = true; break; }}")
        self.indent -= 1
        self.emit("}")
        return fv

    def x_Ternary(self, e):
        tv = self.tmp("_ter")
        ct = self.c_type(e.ty)
        cv = self.gen_expr(e.c)
        self.emit(f"{ct} {tv};")
        self.emit(f"if ({self.truthy_c(cv, e.c.ty)}) {{")
        self.indent += 1
        av = self.gen_expr(e.a)
        self.emit(f"{tv} = {self.coerce(av, e.a.ty, e.ty)};")
        self.indent -= 1
        self.emit("} else {")
        self.indent += 1
        bv = self.gen_expr(e.b)
        self.emit(f"{tv} = {self.coerce(bv, e.b.ty, e.ty)};")
        self.indent -= 1
        self.emit("}")
        return tv

    def x_PostInc(self, e):
        if self._is_map_index(e.e):
            pv = self.gen_map_slot_ptr(e.e)
            tv = self.tmp("_pi")
            self.emit(f"{self.c_type(e.ty)} {tv} = (*{pv});")
            self.emit(f"(*{pv}){e.op};")
            return tv
        lv = self.gen_lvalue(e.e)
        tv = self.tmp("_pi")
        self.emit(f"{self.c_type(e.ty)} {tv} = {lv};")
        self.emit(f"({lv}){e.op};")
        return tv

    def x_Index(self, e):
        if self._is_map_index(e):
            mt = e.e.ty
            self.c_type(mt)
            m = f"{self.mangle(mt.a)}_{self.mangle(mt.n)}"
            mv = self.gen_expr(e.e)
            kv = self.coerce(self.gen_expr(e.i), e.i.ty, mt.a)
            tv = self.tmp("_mg")
            self.emit(f"{self.c_type(mt.n)} {tv} = ak_map_{m}_get({mv}, {kv});")
            return tv
        st = self.gen_index_storage(e)
        if e.ty.k == "struct":
            return f"(&({st}))"
        return st

    def x_Slice(self, e):
        base = self.gen_expr(e.e)
        bt = e.e.ty
        if bt.k == "array":
            bv_p = base
            bv_n = str(bt.n)
        else:
            bv = base if isinstance(e.e, A.Name) else self.tmp("_sb")
            if bv != base:
                self.emit(f"{self.c_type(bt)} {bv} = {base};")
            bv_p = f"{bv}.p"
            bv_n = f"{bv}.n"
        lo = self.tmp("_lo")
        hi = self.tmp("_hi")
        if e.lo is None:
            self.emit(f"int64_t {lo} = 0;")
        else:
            lov = self.gen_expr(e.lo)
            self.emit(f"int64_t {lo} = (int64_t)({lov});")
        if e.hi is None:
            self.emit(f"int64_t {hi} = {bv_n};")
        else:
            hiv = self.gen_expr(e.hi)
            self.emit(f"int64_t {hi} = (int64_t)({hiv});")
        if not self.no_bounds or self.oob_stack:
            self.emit(f"if ({lo} < 0 || {hi} < {lo} || {hi} > {bv_n}) {{")
            self.indent += 1
            self.emit_bounds_fail("slice out of bounds")
            self.indent -= 1
            self.emit("}")
        res_t = self.c_type(e.ty)
        tv = self.tmp("_sl")
        self.emit(f"{res_t} {tv} = {{{bv_p} + {lo}, {hi} - {lo}, 0}};")
        return tv

    def x_Field(self, e):
        if e.kind == "len":
            bt = e.e.ty
            if bt.k == "array":
                return f"(int64_t){bt.n}"
            bv = self.gen_expr(e.e)
            if bt.k == "map":
                mv = self.tmp("_ml")
                self.emit(f"{self.c_type(bt)} {mv} = {bv};")
                return f"({mv} ? {mv}->len : (int64_t)0)"
            return f"({bv}).n"
        if e.kind == "call":
            return self.gen_expr(e.call)
        # struct field
        bv = self.gen_expr(e.e)
        return f"({bv})->{e.name}"

    def x_Call(self, e):
        k = e.kind
        if k == "user":
            inst = e.target
            args = [self.coerce(self.gen_expr(a), a.ty, pt) for a, pt in zip(e.full, inst.ptys)]
            call_c = f"{inst.cname}({', '.join(args)})"
            if e.ty == VOID:
                self.emit(call_c + ";")
                return ""
            tv = self.tmp("_c")
            self.emit(f"{self.c_type(e.ty)} {tv} = {call_c};")
            return tv

        if k == "extern":
            ex = e.target
            if ex not in self.used_externs:
                self.used_externs.append(ex)
            args = []
            for a, pt in zip(e.full, ex.ptys):
                av = self.gen_expr(a)
                if pt == STR:
                    if isinstance(a, A.Str) and all(isinstance(p, bytes) for p in a.parts):
                        args.append(c_bytes_lit(b"".join(a.parts)))
                    else:
                        self.need_sec("cstr")
                        args.append(f"ak_cstr({av})")
                else:
                    args.append(f"({self.c_extern_type(pt)})({av})")
            call_c = f"{ex.name}({', '.join(args)})"
            if ex.ret == VOID:
                self.emit(call_c + ";")
                return ""
            if ex.ret == STR:
                self.used_incs.add("<string.h>")
                self.need_sec("str")
                cs = self.tmp("_cs")
                tv = self.tmp("_ex")
                self.emit(f"const char *{cs} = {call_c};")
                self.emit(f"ak_str {tv} = {{(uint8_t *){cs}, {cs} ? (int64_t)strlen({cs}) : 0, 0}};")
                return tv
            tv = self.tmp("_ex")
            self.emit(f"{self.c_type(ex.ret)} {tv} = ({self.c_type(ex.ret)})({call_c});")
            return tv

        if k == "variant":
            si, idx = e.target
            self.need_sum(si.uid)
            _, vt = si.variants[idx]
            if vt is None:
                return f"({si.cname}){{.tag = {idx}}}"
            av = self.gen_expr(e.full[0])
            return f"({si.cname}){{{idx}, {{.v{idx} = {self.coerce(av, e.full[0].ty, vt)}}}}}"

        if k == "conv":
            a = e.full[0]
            av = self.gen_expr(a)
            if e.target == "cast":
                return f"({self.c_type(e.ty)})({av})"
            if e.target == "str_view":
                return self.coerce(av, a.ty, STR)
            if e.target == "str_fmt":
                at = a.ty
                if at == BOOL:
                    self.need_sec("to_str_bool")
                    fn_c = f"ak_to_str_bool({av})"
                elif at == REAL:
                    self.need_sec("to_str_real")
                    fn_c = f"ak_to_str_real((double)({av}))"
                elif at in (UINT, ULONG):
                    self.need_sec("to_str_u64")
                    fn_c = f"ak_to_str_u64((uint64_t)({av}))"
                else:
                    self.need_sec("to_str_i64")
                    fn_c = f"ak_to_str_i64((int64_t)({av}))"
                tv = self.tmp("_ts")
                self.emit(f"ak_str {tv} = {fn_c};")
                return tv
            # parse from str
            dst = e.ty.a
            sec_map = {
                INT: ("parse_int", "ak_parse_int"),
                LONG: ("parse_i64", "ak_parse_i64"),
                UINT: ("parse_uint", "ak_parse_uint"),
                ULONG: ("parse_u64", "ak_parse_u64"),
                BYTE: ("parse_byte", "ak_parse_byte"),
                REAL: ("parse_real", "ak_parse_real"),
            }
            sn, fn = sec_map[dst]
            self.need_sec(sn)
            tv = self.tmp("_pr")
            self.emit(f"{self.c_type(e.ty)} {tv} = {fn}({self.coerce(av, a.ty, STR)});")
            return tv

        # builtin
        b = e.target
        n = b.name
        if n == "print":
            a = e.full[0]
            av = self.gen_expr(a)
            at = a.ty
            if is_bytes(at):
                self.need_sec("print_str")
                self.emit(f"ak_print_str({self.coerce(av, at, STR)});")
            elif at == BOOL:
                self.need_sec("print_bool")
                self.emit(f"ak_print_bool({av});")
            elif at == REAL:
                self.need_sec("print_real")
                self.emit(f"ak_print_real((double)({av}));")
            elif at in (UINT, ULONG):
                self.need_sec("print_u64")
                self.emit(f"ak_print_u64((uint64_t)({av}));")
            else:
                self.need_sec("print_i64")
                self.emit(f"ak_print_i64((int64_t)({av}));")
            return ""

        if n == "swap":
            a, c = e.full
            la = self.gen_lvalue(a)
            lb = self.gen_lvalue(c)
            ct = self.c_storage_type(a.ty) if isinstance(a, A.Index) and a.ty.k == "struct" else self.c_type(a.ty)
            pa, pb, sw = self.tmp("_pa"), self.tmp("_pb"), self.tmp("_sw")
            self.emit(f"{ct} *{pa} = &({la});")
            self.emit(f"{ct} *{pb} = &({lb});")
            self.emit(f"{ct} {sw} = *{pa}; *{pa} = *{pb}; *{pb} = {sw};")
            return ""

        if n == "len":
            a = e.full[0]
            if a.ty.k == "array":
                return f"(int64_t){a.ty.n}"
            av = self.gen_expr(a)
            if a.ty.k == "map":
                mv = self.tmp("_ml")
                self.emit(f"{self.c_type(a.ty)} {mv} = {av};")
                return f"({mv} ? {mv}->len : (int64_t)0)"
            return f"({av}).n"

        if n == "push":
            a, v = e.full
            at = a.ty
            el = elem_of(at)
            pfn = self.need_push(at)
            lv = self.gen_lvalue(a)
            vv = self.gen_expr(v)
            if el.k == "struct":
                cn = self.struct_cname(el.a)
                val_c = f"({cn}){{0}}" if v.ty == NIL else f"*({vv})"
            else:
                val_c = self.coerce(vv, v.ty, el)
            self.emit(f"{pfn}(&({lv}), {val_c});")
            return ""

        if n == "sort":
            a = e.full[0]
            av = self.gen_expr(a)
            at = a.ty
            el = elem_of(at)
            sl = self.tmp("_sa")
            if at.k == "array":
                self.emit(f"{self.c_type(mk_slice(at.a))} {sl} = {self.to_slice(av, at)};")
            else:
                self.emit(f"{self.c_type(at)} {sl} = {av};")
            cmp_inst = getattr(e, "cmp_inst", None)
            if cmp_inst is not None:
                cfn = self.need_cmp_sort(el, cmp_inst)
            else:
                cfn = self.need_def_sort(el)
            st = self.c_storage_type(el)
            self.emit(f"if ({sl}.n > 1) qsort({sl}.p, (size_t){sl}.n, sizeof({st}), {cfn});")
            return ""

        if n == "sorted":
            a = e.full[0]
            av = self.gen_expr(a)
            at = a.ty
            sl = self.tmp("_sr")
            if at.k == "array":
                self.emit(f"{self.c_type(mk_slice(at.a))} {sl} = {self.to_slice(av, at)};")
            else:
                self.emit(f"{self.c_type(at)} {sl} = {av};")
            el = elem_of(at)
            ok = self.tmp("_ok")
            iv = self.tmp("_i")
            self.emit(f"bool {ok} = true;")
            self.emit(f"for (int64_t {iv} = 1; {iv} < {sl}.n; {iv}++) {{")
            self.indent += 1
            if is_bytes(el):
                self.need_sec("str_cmp")
                cmp_c = f"ak_str_cmp({sl}.p[{iv} - 1], {sl}.p[{iv}]) > 0"
            else:
                cmp_c = f"{sl}.p[{iv} - 1] > {sl}.p[{iv}]"
            self.emit(f"if ({cmp_c}) {{ {ok} = false; break; }}")
            self.indent -= 1
            self.emit("}")
            return ok

        # Non-intrinsic core function
        self.need_sec(n)
        args = [self.coerce(self.gen_expr(a), a.ty, pt) for a, pt in zip(e.full, b.params)]
        call_c = f"{b.cname}({', '.join(args)})"
        if e.ty == VOID:
            self.emit(call_c + ";")
            return ""
        tv = self.tmp("_b")
        self.emit(f"{self.c_type(e.ty)} {tv} = {call_c};")
        return tv

    def x_StructLit(self, e):
        self.need_sec("arena")
        st = e.decl
        self.need_struct(st.uid)
        cn = st.cname
        tv = self.tmp("_st")
        self.emit(f"{cn} *{tv} = ({cn} *)ak_alloc(ak_amb, sizeof({cn}));")
        for fname, val_e, _, _ in e.inits:
            v = self.gen_expr(val_e)
            ft = st.fields[fname]
            self.emit(f"{tv}->{fname} = {self.coerce(v, val_e.ty, ft)};")
        for fname, def_e in getattr(e, "defaults", []):
            v = self.gen_expr(def_e)
            ft = st.fields[fname]
            self.emit(f"{tv}->{fname} = {self.coerce(v, def_e.ty, ft)};")
        return tv

    def x_MapLit(self, e):
        mt = e.ty
        mc = self.c_type(mt)
        m = f"{self.mangle(mt.a)}_{self.mangle(mt.n)}"
        tv = self.tmp("_ml")
        self.emit(f"{mc} {tv} = ak_map_{m}_new(ak_amb);")
        for ke, ve in e.pairs:
            kv = self.coerce(self.gen_expr(ke), ke.ty, mt.a)
            vv = self.coerce(self.gen_expr(ve), ve.ty, mt.n)
            self.emit(f"(*ak_map_{m}_slot(&{tv}, {kv})) = {vv};")
        return tv

    def x_New(self, e):
        self.need_sec("arena")
        ar = f"&{e.ar_sym.cname}" if e.ar_sym is not None else "ak_amb"
        if e.count is not None:
            el = e.ty.a
            cv = self.gen_expr(e.count)
            nv = self.tmp("_cnt")
            self.emit(f"int64_t {nv} = (int64_t)({cv});")
            if not self.no_bounds or self.oob_stack:
                self.emit(f"if ({nv} < 0) {{")
                self.indent += 1
                self.emit_bounds_fail("negative allocation size")
                self.indent -= 1
                self.emit("}")
            st = self.c_storage_type(el)
            sct = self.c_type(e.ty)
            tv = self.tmp("_nw")
            self.emit(f"{st} *{tv}_p = {nv} > 0 ? ({st} *)ak_alloc({ar}, (size_t){nv} * sizeof({st})) : NULL;")
            self.emit(f"{sct} {tv} = {{{tv}_p, {nv}, {nv}}};")
            return tv
        # Single allocation
        if e.ty.k == "map":
            mc = self.c_type(e.ty)
            m = f"{self.mangle(e.ty.a)}_{self.mangle(e.ty.n)}"
            tv = self.tmp("_nw")
            self.emit(f"{mc} {tv} = ak_map_{m}_new({ar});")
            return tv
        if e.ty.k == "struct":
            self.need_struct(e.ty.a)
            cn = self.struct_cname(e.ty.a)
            tv = self.tmp("_nw")
            self.emit(f"{cn} *{tv} = ({cn} *)ak_alloc({ar}, sizeof({cn}));")
            return tv
        inner = e.ty.a
        it = self.c_storage_type(inner)
        tv = self.tmp("_nw")
        self.emit(f"{it} *{tv} = ({it} *)ak_alloc({ar}, sizeof({it}));")
        return tv

    def x_ArrayLit(self, e):
        self.need_sec("arena")
        el = e.ty.a
        n = len(e.items)
        st = self.c_storage_type(el)
        pv = self.tmp("_ap")
        self.emit(f"{st} *{pv} = ({st} *)ak_alloc(ak_amb, {n} * sizeof({st}));")
        for i, x in enumerate(e.items):
            v = self.gen_expr(x)
            if el.k == "struct":
                self.emit(f"{pv}[{i}] = *({v});")
            else:
                self.emit(f"{pv}[{i}] = {self.coerce(v, x.ty, el)};")
        return pv

    def x_Comp(self, e):
        self.need_sec("arena")
        el = e.ty.a
        st = self.c_storage_type(el)
        sct = self.c_type(e.ty)
        res_v = self.tmp("_cp")
        self.emit(f"{sct} {res_v} = {{NULL, 0, 0}};")
        self.emit("{")
        self.indent += 1
        mode = e.mode
        if mode == "count":
            vsym = e.syms[0]
            ct = self.c_type(vsym.ty)
            lim = self.tmp("_n")
            it_v = self.gen_expr(e.it)
            self.emit(f"{ct} {lim} = ({ct})({it_v});")
            self.emit(f"if ({lim} > 0) {{")
            self.indent += 1
            self.emit(f"{res_v}.p = ({st} *)ak_alloc(ak_amb, (size_t){lim} * sizeof({st}));")
            self.emit(f"{res_v}.n = (int64_t){lim};")
            self.emit(f"{res_v}.cap = (int64_t){lim};")
            self.emit(f"for ({ct} {vsym.cname} = 0; {vsym.cname} < {lim}; {vsym.cname}++) {{")
            self.indent += 1
            if not vsym.used:
                self.emit(f"(void){vsym.cname};")
            ev = self.gen_expr(e.e)
            if el.k == "struct":
                self.emit(f"{res_v}.p[{vsym.cname}] = *({ev});")
            else:
                self.emit(f"{res_v}.p[{vsym.cname}] = {self.coerce(ev, e.e.ty, el)};")
            self.indent -= 1
            self.emit("}")
            self.indent -= 1
            self.emit("}")
        elif mode == "range":
            vsym = e.syms[0]
            ct = self.c_type(vsym.ty)
            lo_v = self.gen_expr(e.it.lo)
            hi_v = self.gen_expr(e.it.hi)
            lo = self.tmp("_lo")
            hi = self.tmp("_hi")
            k = self.tmp("_k")
            self.emit(f"{ct} {lo} = ({ct})({lo_v});")
            self.emit(f"{ct} {hi} = ({ct})({hi_v});")
            self.emit(f"if ({hi} > {lo}) {{")
            self.indent += 1
            self.emit(f"int64_t {k} = 0;")
            self.emit(f"{res_v}.n = (int64_t)({hi} - {lo});")
            self.emit(f"{res_v}.cap = {res_v}.n;")
            self.emit(f"{res_v}.p = ({st} *)ak_alloc(ak_amb, (size_t){res_v}.n * sizeof({st}));")
            self.emit(f"for ({ct} {vsym.cname} = {lo}; {vsym.cname} < {hi}; {vsym.cname}++) {{")
            self.indent += 1
            if not vsym.used:
                self.emit(f"(void){vsym.cname};")
            ev = self.gen_expr(e.e)
            if el.k == "struct":
                self.emit(f"{res_v}.p[{k}++] = *({ev});")
            else:
                self.emit(f"{res_v}.p[{k}++] = {self.coerce(ev, e.e.ty, el)};")
            self.indent -= 1
            self.emit("}")
            self.indent -= 1
            self.emit("}")
        elif mode == "map":
            it_v = self.gen_expr(e.it)
            it_t = e.it.ty
            mp_v = self.tmp("_mp")
            ml_v = self.tmp("_ml")
            mi_v = self.tmp("_mi")
            self.emit(f"{self.c_type(it_t)} {mp_v} = {it_v};")
            self.emit(f"int64_t {ml_v} = {mp_v} ? {mp_v}->len : 0;")
            self.emit(f"if ({ml_v} > 0) {{")
            self.indent += 1
            self.emit(f"{res_v}.p = ({st} *)ak_alloc(ak_amb, (size_t){ml_v} * sizeof({st}));")
            self.emit(f"{res_v}.n = {ml_v};")
            self.emit(f"{res_v}.cap = {ml_v};")
            self.emit(f"for (int64_t {mi_v} = 0; {mi_v} < {ml_v}; {mi_v}++) {{")
            self.indent += 1
            ksym = e.syms[0]
            self.emit(f"{self.c_type(ksym.ty)} {ksym.cname} = {mp_v}->ent[{mi_v}].k;")
            if not ksym.used:
                self.emit(f"(void){ksym.cname};")
            if len(e.syms) == 2:
                vsym = e.syms[1]
                self.emit(f"{self.c_type(vsym.ty)} {vsym.cname} = {mp_v}->ent[{mi_v}].v;")
                if not vsym.used:
                    self.emit(f"(void){vsym.cname};")
            ev = self.gen_expr(e.e)
            if el.k == "struct":
                self.emit(f"{res_v}.p[{mi_v}] = *({ev});")
            else:
                self.emit(f"{res_v}.p[{mi_v}] = {self.coerce(ev, e.e.ty, el)};")
            self.indent -= 1
            self.emit("}")
            self.indent -= 1
            self.emit("}")
        else:
            it_v = self.gen_expr(e.it)
            it_t = e.it.ty
            sl = self.tmp("_sl")
            if it_t.k == "array":
                self.emit(f"{self.c_type(mk_slice(it_t.a))} {sl} = {self.to_slice(it_v, it_t)};")
            else:
                self.emit(f"{self.c_type(it_t)} {sl} = {it_v};")
            idx_v = e.syms[0].cname if len(e.syms) == 2 else self.tmp("_i")
            vsym = e.syms[-1]
            self.emit(f"if ({sl}.n > 0) {{")
            self.indent += 1
            self.emit(f"{res_v}.p = ({st} *)ak_alloc(ak_amb, (size_t){sl}.n * sizeof({st}));")
            self.emit(f"{res_v}.n = {sl}.n;")
            self.emit(f"{res_v}.cap = {sl}.n;")
            self.emit(f"for (int64_t {idx_v} = 0; {idx_v} < {sl}.n; {idx_v}++) {{")
            self.indent += 1
            if len(e.syms) == 2 and not e.syms[0].used:
                self.emit(f"(void){idx_v};")
            if vsym.ty.k == "struct":
                self.emit(f"{self.c_type(vsym.ty)} {vsym.cname} = &{sl}.p[{idx_v}];")
            else:
                self.emit(f"{self.c_type(vsym.ty)} {vsym.cname} = {sl}.p[{idx_v}];")
            if not vsym.used:
                self.emit(f"(void){vsym.cname};")
            ev = self.gen_expr(e.e)
            if el.k == "struct":
                self.emit(f"{res_v}.p[{idx_v}] = *({ev});")
            else:
                self.emit(f"{res_v}.p[{idx_v}] = {self.coerce(ev, e.e.ty, el)};")
            self.indent -= 1
            self.emit("}")
            self.indent -= 1
            self.emit("}")
        self.indent -= 1
        self.emit("}")
        return res_v

    def x_Try(self, e):
        v = self.gen_expr(e.e)
        rv = self.tmp("_tr")
        self.emit(f"{self.c_type(e.e.ty)} {rv} = {v};")
        self.emit(f"if ({rv}.err) {{")
        self.indent += 1
        self.emit_return_err(f"{rv}.err")
        self.indent -= 1
        self.emit("}")
        if e.ty == VOID:
            return ""
        return f"{rv}.v"

    def x_Else(self, e):
        res_ty = e.ty
        is_void = res_ty == VOID
        tv = "" if is_void else self.tmp("_el")
        if not is_void:
            self.emit(f"{self.c_type(res_ty)} {tv} = {self.c_zero(res_ty)};")
        lbl_fail = self.tmp("_elf")
        lbl_end = self.tmp("_ele")
        self.emit("{")
        self.indent += 1
        self.oob_stack.append(lbl_fail)
        ev = self.gen_expr(e.e)
        self.oob_stack.pop()
        if e.mode == "err":
            rv = self.tmp("_er")
            self.emit(f"{self.c_type(e.e.ty)} {rv} = {ev};")
            self.emit(f"if ({rv}.err) goto {lbl_fail};")
            if not is_void:
                self.emit(f"{tv} = {self.coerce(f'{rv}.v', e.e.ty.a, res_ty)};")
        else:
            if not is_void:
                self.emit(f"{tv} = {self.coerce(ev, e.e.ty, res_ty)};")
        self.emit(f"goto {lbl_end};")
        self.emit(f"{lbl_fail}:;")
        if isinstance(e.alt, A.Stmt):
            self.gen_stmt(e.alt)
        else:
            av = self.gen_expr(e.alt)
            if not is_void:
                self.emit(f"{tv} = {self.coerce(av, e.alt.ty, res_ty)};")
        self.emit(f"{lbl_end}:;")
        self.indent -= 1
        self.emit("}")
        return tv

    def x_ElseBlock(self, e):
        res_ty = e.ty
        is_void = res_ty == VOID
        tv = "" if is_void else self.tmp("_eb")
        if not is_void:
            self.emit(f"{self.c_type(res_ty)} {tv} = {self.c_zero(res_ty)};")
        lbl_fail = self.tmp("_ebf")
        lbl_end = self.tmp("_ebe")
        self.emit("{")
        self.indent += 1
        self.oob_stack.append(lbl_fail)
        ev = self.gen_expr(e.e)
        self.oob_stack.pop()
        if e.mode == "err":
            rv = self.tmp("_er")
            self.emit(f"{self.c_type(e.e.ty)} {rv} = {ev};")
            self.emit(f"if ({rv}.err) goto {lbl_fail};")
            if not is_void:
                self.emit(f"{tv} = {self.coerce(f'{rv}.v', e.e.ty.a, res_ty)};")
        else:
            if not is_void:
                self.emit(f"{tv} = {self.coerce(ev, e.e.ty, res_ty)};")
        self.emit(f"goto {lbl_end};")
        self.emit(f"{lbl_fail}:;")
        self.push_frame("block")
        self.gen_stmts(e.body)
        self.pop_frame(emit_now=True)
        self.emit(f"{lbl_end}:;")
        self.indent -= 1
        self.emit("}")
        return tv

    def x_MatchE(self, e):
        tv = self.tmp("_m")
        self.emit(f"{self.c_type(e.ty)} {tv} = {self.c_zero(e.ty)};")
        self._gen_match(e, dst_var=tv)
        return tv


def emit_c(ck, main_body, insts, no_bounds=False, reachable_globals=None):
    cg = CodegenC(ck, main_body, insts, no_bounds=no_bounds, reachable_globals=reachable_globals)
    return cg.generate()
