"""Formal call-graph reachability (tree-shaking) starting from entry `main`."""
from dataclasses import fields, is_dataclass
from . import nodes as A


def _walk_checked(roots):
    """Walk all reachable AST nodes in checked statements/expressions, including synthesized calls & defaults."""
    stack = list(roots) if isinstance(roots, (list, tuple)) else [roots]
    seen_ids = set()
    while stack:
        x = stack.pop()
        if x is None:
            continue
        if isinstance(x, (list, tuple)):
            stack.extend(x)
            continue
        if not (is_dataclass(x) and not isinstance(x, type)):
            continue
        oid = id(x)
        if oid in seen_ids:
            continue
        seen_ids.add(oid)
        yield x
        # Synthesized UFCS / qualified module calls live on Field.call
        if isinstance(x, A.Field) and x.call is not None:
            stack.append(x.call)
        # Filled default arguments live on Call.full
        if isinstance(x, A.Call) and x.full is not None:
            stack.append(x.full)
        # Filled struct default expressions live on StructLit.defaults
        if isinstance(x, A.StructLit):
            for _, def_e in getattr(x, "defaults", ()):
                stack.append(def_e)
        for f in fields(x):
            if f.name in ("sym", "syms", "target", "decl", "call", "ar_sym", "variant", "idx_sym", "full"):
                continue
            v = getattr(x, f.name, None)
            if isinstance(v, (list, tuple)) or is_dataclass(v):
                stack.append(v)


def compute_reachable(ck, main_body, insts):
    """Compute transitive call-graph closure from `main_body`.

    Returns:
        reachable_insts: list of reachable monomorphised Insts in deterministic order
        reachable_externs: set of reachable ExternInfo objects
        reachable_libs: list of C library names (-l<lib>) required by reachable externs
        reachable_globals: set of reachable global symbol names
    """
    inst_by_key = {inst.key: inst for inst in insts}
    visited_insts = set()
    reachable_externs = set()
    reachable_globals = set()
    worklist = []

    def scan_nodes(stmts):
        for n in _walk_checked(stmts):
            if isinstance(n, A.Call):
                if n.kind == "user" and n.target is not None:
                    key = n.target.key
                    if key not in visited_insts and key in inst_by_key:
                        visited_insts.add(key)
                        worklist.append(inst_by_key[key])
                elif n.kind == "extern" and n.target is not None:
                    reachable_externs.add(n.target)
                elif n.kind == "builtin":
                    cmp_inst = getattr(n, "cmp_inst", None)
                    if cmp_inst is not None:
                        key = cmp_inst.key
                        if key not in visited_insts and key in inst_by_key:
                            visited_insts.add(key)
                            worklist.append(inst_by_key[key])
            elif isinstance(n, A.Name):
                sy = n.sym
                if sy is not None and sy.kind == "global":
                    reachable_globals.add(sy.name)
            elif isinstance(n, A.DeclZero):
                for sy in n.syms:
                    if sy.kind == "global":
                        reachable_globals.add(sy.name)
            elif isinstance(n, A.Assign):
                for sy in n.decl:
                    if sy is not None and sy.kind == "global":
                        reachable_globals.add(sy.name)

    scan_nodes(main_body)
    idx = 0
    while idx < len(worklist):
        inst = worklist[idx]
        idx += 1
        scan_nodes(inst.body)

    reachable_insts = [inst for inst in insts if inst.key in visited_insts]
    reachable_libs = []
    for ex in reachable_externs:
        for lib in ex.libs:
            if lib not in reachable_libs:
                reachable_libs.append(lib)
    return reachable_insts, reachable_externs, reachable_libs, reachable_globals
