"""AST nodes. Fields after `line, col` are filled by the checker (annotations)."""
from dataclasses import dataclass, field
from typing import Any, List, Optional


@dataclass(eq=False)
class Node:
    line: int = 0
    col: int = 0


# ---- type syntax
@dataclass(eq=False)
class TyName(Node):
    name: str = ""


@dataclass(eq=False)
class TySlice(Node):
    elem: Any = None


@dataclass(eq=False)
class TyArr(Node):
    n: Any = None
    elem: Any = None


@dataclass(eq=False)
class TyPtr(Node):
    elem: Any = None


@dataclass(eq=False)
class TyMap(Node):
    key: Any = None
    val: Any = None


# ---- expressions (ty = checked type, lv = arena level)
@dataclass(eq=False)
class Expr(Node):
    ty: Any = field(default=None, init=False)
    lv: int = field(default=0, init=False)


@dataclass(eq=False)
class Num(Expr):
    val: int = 0
    suffix: str = ""


@dataclass(eq=False)
class Real(Expr):
    val: float = 0.0


@dataclass(eq=False)
class Str(Expr):
    parts: list = field(default_factory=list)  # bytes | (Expr, fmt)


@dataclass(eq=False)
class Char(Expr):
    val: int = 0


@dataclass(eq=False)
class Bool(Expr):
    val: bool = False


@dataclass(eq=False)
class Nil(Expr):
    pass


@dataclass(eq=False)
class Name(Expr):
    id: str = ""
    sym: Any = field(default=None, init=False)


@dataclass(eq=False)
class Unary(Expr):
    op: str = ""
    e: Any = None


@dataclass(eq=False)
class Bin(Expr):
    op: str = ""
    l: Any = None
    r: Any = None


@dataclass(eq=False)
class Not(Expr):
    e: Any = None


@dataclass(eq=False)
class Index(Expr):
    e: Any = None
    i: Any = None
    safe: bool = field(default=False, init=False)


@dataclass(eq=False)
class Slice(Expr):
    e: Any = None
    lo: Any = None
    hi: Any = None


@dataclass(eq=False)
class Field(Expr):
    e: Any = None
    name: str = ""
    args: Optional[list] = None  # None: no parens
    kind: str = field(default="", init=False)  # field | len | call
    call: Any = field(default=None, init=False)  # synthesized Call for ufcs


@dataclass(eq=False)
class Call(Expr):
    fn: Any = None  # Name or Field
    args: list = field(default_factory=list)
    target: Any = field(default=None, init=False)
    kind: str = field(default="", init=False)
    full: list = field(default=None, init=False)  # args incl. defaults


@dataclass(eq=False)
class Try(Expr):
    e: Any = None
    implicit: bool = False


@dataclass(eq=False)
class Else(Expr):
    e: Any = None
    alt: Any = None  # Expr or a jump Stmt (Ret/ErrS/Break/Continue)


@dataclass(eq=False)
class Ternary(Expr):
    c: Any = None
    a: Any = None
    b: Any = None


@dataclass(eq=False)
class ArrayLit(Expr):
    items: list = field(default_factory=list)


@dataclass(eq=False)
class Comp(Expr):
    e: Any = None
    vars: list = field(default_factory=list)
    it: Any = None
    syms: list = field(default_factory=list, init=False)


@dataclass(eq=False)
class StructLit(Expr):
    name: str = ""
    inits: list = field(default_factory=list)  # (name, Expr, line, col)
    decl: Any = field(default=None, init=False)


@dataclass(eq=False)
class MapLit(Expr):
    tyn: Any = None
    pairs: list = field(default_factory=list)  # (key_expr, val_expr)


@dataclass(eq=False)
class New(Expr):
    count: Any = None  # None: single value
    tyn: Any = None
    arena: Any = None
    ar_sym: Any = field(default=None, init=False)


@dataclass(eq=False)
class MatchE(Expr):
    subject: Any = None
    arms: list = field(default_factory=list)  # Arm
    els: Any = None  # Arm body or None
    is_expr: bool = False


@dataclass(eq=False)
class Arm(Node):
    pat: Any = None  # Expr | (variant, bindname, line, col)
    body: Any = None  # Stmt
    sym: Any = field(default=None, init=False)
    variant: Any = field(default=None, init=False)


@dataclass(eq=False)
class Range(Expr):
    lo: Any = None
    hi: Any = None


@dataclass(eq=False)
class PostInc(Expr):
    e: Any = None
    op: str = "++"


@dataclass(eq=False)
class AssignE(Expr):  # `n = f()` used as a loop/if condition
    target: Any = None
    value: Any = None
    sym: Any = field(default=None, init=False)
    declared: bool = field(default=False, init=False)


# ---- statements
@dataclass(eq=False)
class Stmt(Node):
    pass


@dataclass(eq=False)
class Assign(Stmt):
    targets: list = field(default_factory=list)
    op: str = "="
    values: list = field(default_factory=list)
    decl: list = field(default_factory=list, init=False)  # per target: Sym if it declares


@dataclass(eq=False)
class DeclZero(Stmt):
    names: list = field(default_factory=list)  # (name, line, col)
    tyn: Any = None
    init: Any = None
    syms: list = field(default_factory=list, init=False)


@dataclass(eq=False)
class IncDec(Stmt):
    target: Any = None
    op: str = "++"


@dataclass(eq=False)
class Ret(Stmt):
    vals: list = field(default_factory=list)


@dataclass(eq=False)
class ErrS(Stmt):
    val: Any = None


@dataclass(eq=False)
class Break(Stmt):
    pass


@dataclass(eq=False)
class Continue(Stmt):
    pass


@dataclass(eq=False)
class ExprS(Stmt):
    e: Any = None
    tail: bool = field(default=False, init=False)


@dataclass(eq=False)
class If(Stmt):
    conds: list = field(default_factory=list)
    bodies: list = field(default_factory=list)  # list of list[Stmt]
    els: Optional[list] = None


@dataclass(eq=False)
class While(Stmt):
    cond: Any = None
    body: list = field(default_factory=list)


@dataclass(eq=False)
class For(Stmt):
    vars: list = field(default_factory=list)  # (name, line, col)
    it: Any = None
    body: list = field(default_factory=list)
    syms: list = field(default_factory=list, init=False)
    alias: bool = field(default=False, init=False)
    idx_sym: Any = field(default=None, init=False)


@dataclass(eq=False)
class ScopeS(Stmt):
    name: Optional[str] = None
    body: list = field(default_factory=list)
    sym: Any = field(default=None, init=False)


@dataclass(eq=False)
class Finally(Stmt):
    stmt: Any = None


@dataclass(eq=False)
class ElseBlock(Stmt):  # expr else <block>
    e: Any = None
    body: list = field(default_factory=list)
    ty: Any = field(default=None, init=False)
    lv: int = field(default=0, init=False)
    mode: str = field(default="err", init=False)


@dataclass(eq=False)
class MatchS(Stmt):
    m: Any = None


# ---- items
@dataclass(eq=False)
class Param(Node):
    name: str = ""
    tyn: Any = None
    default: Any = None


@dataclass(eq=False)
class FnDef(Node):
    name: str = ""
    params: list = field(default_factory=list)
    rtyn: Any = None
    bang: bool = False
    body: Optional[list] = None  # None: signature only
    order: int = 0
    module: Any = None


@dataclass(eq=False)
class TypeDef(Node):
    name: str = ""
    fields: list = field(default_factory=list)  # (name, tyn, default, line, col)
    variants: Optional[list] = None  # (name, tyn|None, line, col)
    module: Any = None


@dataclass(eq=False)
class Use(Node):
    path: list = field(default_factory=list)


@dataclass(eq=False)
class Extern(Node):
    abi: str = "C"
    libs: list = field(default_factory=list)
    sigs: list = field(default_factory=list)  # FnDef (no body)


@dataclass(eq=False)
class Program(Node):
    items: list = field(default_factory=list)  # FnDef | TypeDef | Use | Extern
    stmts: list = field(default_factory=list)  # top-level statements (implicit main)
    path: str = ""
