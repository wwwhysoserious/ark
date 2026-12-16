"""ark compiler package (v0.2, Python -> C99 with multi-file modules & formal tree-shaking)."""
from .errors import CompileError
from .lexer import lex
from .parser import parse, MultiError
from .loader import load_program
from .checker import check
from .reach import compute_reachable
from .codegen_c import emit_c


def compile_to_c(src, path="<stdin>", no_bounds=False, include_dirs=()):
    """Load modules, parse, type-check, tree-shake, and emit C99 source.

    Returns (c_src, libs) or raises CompileError/MultiError.
    """
    root_mod, all_modules = load_program(src, path=path, include_dirs=include_dirs)
    ck, main_body, insts = check(root_mod.prog, no_bounds=no_bounds, root_mod=root_mod, all_modules=all_modules)
    if ck.errs:
        errs = sorted(ck.errs, key=lambda e: (e.line, e.col))
        raise MultiError(errs)
    reach_insts, _reach_externs, reach_libs, reach_globals = compute_reachable(ck, main_body, insts)
    c_src = emit_c(ck, main_body, reach_insts, no_bounds=no_bounds, reachable_globals=reach_globals)
    return c_src, reach_libs
