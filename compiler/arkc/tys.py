"""Type representation and the (small) type algebra of ark."""


class Ty:
    __slots__ = ("k", "a", "n")

    def __init__(self, k, a=None, n=None):
        self.k, self.a, self.n = k, a, n  # kind, argument (elem/name/inner), array length

    def __eq__(self, o):
        return isinstance(o, Ty) and self.k == o.k and self.a == o.a and self.n == o.n

    def __hash__(self):
        return hash((self.k, self.a, self.n))

    def __repr__(self):
        k = self.k
        if k == "slice":
            return f"[]{self.a}"
        if k == "array":
            return f"[{self.n}]{self.a}"
        if k == "ptr":
            return f"*{self.a}"
        if k == "res":
            return f"{self.a}!"
        if k in ("struct", "sum"):
            return self.a
        if k == "range":
            return f"{self.a}..{self.a}"
        if k == "map":
            return f"map[{self.a}]{self.n}"
        return k


def P(name):
    return Ty(name)


INT, LONG, UINT, ULONG, BYTE, REAL, BOOL, STR = (P(n) for n in "int long uint ulong byte real bool str".split())
VOID, UNK, NIL, ARENA = P("void"), P("?"), P("nil"), P("arena")
PRIMS = {t.k: t for t in (INT, LONG, UINT, ULONG, BYTE, REAL, BOOL, STR)}
INTS = (INT, LONG, UINT, ULONG, BYTE)
RANK = {"byte": 0, "int": 1, "uint": 2, "long": 3, "ulong": 4}
BYTES = Ty("slice", BYTE)


def slice_of(t):
    return STR if t == BYTE else Ty("slice", t)  # []byte is the same C type as str; checker keeps both


def mk_slice(t):
    return Ty("slice", t)


def arr(t, n):
    return Ty("array", t, n)


def ptr(t):
    return t if t.k == "struct" else Ty("ptr", t)


def struct(name):
    return Ty("struct", name)


def sumt(name):
    return Ty("sum", name)


def res(t):
    return Ty("res", t)


def map_ty(k, v):
    return Ty("map", STR if is_bytes(k) else k, v)


def is_int(t):
    return t in INTS


def is_num(t):
    return t in INTS or t == REAL


def is_bytes(t):
    return t == STR or t == BYTES


def is_unk(t):
    if t == UNK:
        return True
    if t.k == "map":
        return (isinstance(t.a, Ty) and is_unk(t.a)) or (isinstance(t.n, Ty) and is_unk(t.n))
    return t.k in ("slice", "array", "ptr", "res", "range") and isinstance(t.a, Ty) and is_unk(t.a)


def has_ptr(t):
    return t.k in ("str", "slice", "array", "ptr", "struct", "sum", "map")


def elem_of(t):
    if t == STR:
        return BYTE
    if t.k in ("slice", "array", "ptr"):
        return t.a
    return None


def arith(a, b):
    """C usual arithmetic conversions on LP64 (int=32 bit, long=64 bit)."""
    if a == REAL or b == REAL:
        return REAL
    a = INT if a in (BYTE, BOOL) else a
    b = INT if b in (BYTE, BOOL) else b
    if a == b:
        return a
    if ULONG in (a, b):
        return ULONG
    if LONG in (a, b):
        return LONG
    return UINT


def promote(a):
    return INT if a in (BYTE, BOOL) else a


def assignable(dst, src):
    if dst == src or is_unk(dst) or is_unk(src):
        return True
    if is_int(dst):
        return is_int(src) or src == BOOL
    if dst == REAL:
        return is_num(src)
    if is_bytes(dst):
        return is_bytes(src) or (src.k == "array" and src.a == BYTE) or src == NIL
    if dst.k == "slice":
        return (src.k in ("slice", "array") and src.a == dst.a) or src == NIL
    if dst.k in ("ptr", "struct"):
        return src == NIL or (src.k in ("ptr", "struct") and src.a == dst.a)
    if dst.k == "map":
        return src == NIL or (src.k == "map" and dst.a == src.a and dst.n == src.n)
    return False


def join(a, b):
    """Common type of two branches / returns, or None."""
    if is_unk(a):
        return b
    if is_unk(b) or a == b:
        return a
    if is_num(a) and is_num(b):
        return arith(a, b)
    if a == BOOL and is_int(b) or b == BOOL and is_int(a):
        return arith(a, b)
    if is_bytes(a) and is_bytes(b):
        return STR
    if a == NIL and b.k in ("ptr", "struct", "slice", "str", "map"):
        return b
    if b == NIL and a.k in ("ptr", "struct", "slice", "str", "map"):
        return a
    if a.k == "array" and b.k == "array" and a.a == b.a:
        return mk_slice(a.a)
    if a.k == "array" and b.k == "slice" and a.a == b.a:
        return b
    if b.k == "array" and a.k == "slice" and a.a == b.a:
        return a
    return None


def decay(t):
    """Array values decay to slices when passed around."""
    return mk_slice(t.a) if t.k == "array" else t
