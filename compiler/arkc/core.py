"""Loads core/<mod>/<mod>.ak (signatures, parsed by the real parser) and core/<mod>/<mod>.c (tree-shaken C runtime)."""
import re
from pathlib import Path
from . import nodes as A
from . import tys as T
from .parser import parse

CORE_DIR = Path(__file__).resolve().parent.parent.parent / "core"
MODS = ("mem", "io", "str", "sys", "map")


class Builtin:
    def __init__(self, name, params, ret, fallible, mod, intrinsic):
        self.name, self.params, self.ret, self.fallible = name, params, ret, fallible
        self.mod, self.intrinsic = mod, intrinsic
        self.cname = "ak_" + name


def basic_type(tyn):
    if isinstance(tyn, A.TyName):
        return T.PRIMS[tyn.name]
    if isinstance(tyn, A.TySlice):
        return T.mk_slice(basic_type(tyn.elem))
    raise ValueError("core signature type")


_cache = {}


def load():
    if "v" in _cache:
        return _cache["v"]
    builtins, globs = {}, {}
    for m in MODS:
        prog = parse((CORE_DIR / m / f"{m}.ak").read_text(), str(CORE_DIR / m / f"{m}.ak"), sigfile=True)
        for it in prog.items:
            ps = [basic_type(p.tyn) if p.tyn else None for p in it.params]
            ret = basic_type(it.rtyn) if it.rtyn else T.VOID
            intr = any(p is None for p in ps)
            if it.name == "int":
                ret = T.INT
            elif it.name == "real":
                ret = T.REAL
            builtins[it.name] = Builtin(it.name, ps, ret, it.bang, m, intr)
        for st in prog.stmts:
            if isinstance(st, A.DeclZero):
                for n, _, _ in st.names:
                    globs[n] = basic_type(st.tyn)
    secs = {}
    for m in MODS:
        txt = (CORE_DIR / m / f"{m}.c").read_text()
        for blk in re.split(r"^//@", txt, flags=re.M)[1:]:
            head, _, body = blk.partition("\n")
            parts = head.split()
            name = parts[0]
            kv = dict(x.split("=", 1) for x in parts[1:])
            secs[name] = {
                "deps": [d for d in kv.get("deps", "").split(",") if d],
                "types": [t for t in kv.get("types", "").split(";") if t],
                "inc": [h for h in kv.get("inc", "").split(",") if h],
                "code": body.rstrip() + "\n", "mod": m,
            }
    _cache["v"] = (builtins, globs, secs)
    return _cache["v"]
