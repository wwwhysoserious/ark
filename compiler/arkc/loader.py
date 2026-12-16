"""Multi-file module loader: resolves `use mod` / `use dir/mod`, detects cycles, collects public type names."""
import re
from pathlib import Path
from . import nodes as A
from .errors import CompileError
from .lexer import lex
from .parser import Parser, MultiError

CORE_NOOP_MODS = frozenset(("io", "fs", "str", "net", "mem", "sys"))


class ModuleUnit:
    def __init__(self, key, mtag, path, prog, imports=None):
        self.key = key          # canonical unique key (resolved path string or "<entry>")
        self.mtag = mtag        # "" for root module, sanitized unique tag for imported modules
        self.path = path        # display path
        self.prog = prog        # A.Program
        self.imports = imports or {}  # alias -> ModuleUnit
        self.import_list = []   # ordered [(alias, ModuleUnit, use_node)]
        # Filled by Checker
        self.fns = {}
        self.structs = {}
        self.sums = {}
        self.variants = {}
        self.externs = {}


def _sanitize_tag(parts):
    raw = "_".join(parts)
    s = re.sub(r"[^A-Za-z0-9_]", "_", raw)
    if not s or s[0].isdigit():
        s = "m_" + s
    return s


def _scan_top_uses(toks):
    """Scan top-level `use path` statements from token stream before full parsing."""
    uses = []
    depth = 0
    i, n = 0, len(toks)
    while i < n:
        t = toks[i]
        if t.kind == "indent":
            depth += 1
        elif t.kind == "dedent":
            depth = max(0, depth - 1)
        elif depth == 0 and t.kind == "kw" and t.val == "use":
            j = i + 1
            if j < n and (toks[j].kind == "id" or (toks[j].kind == "kw" and toks[j].val == "str")):
                parts = [toks[j].val]
                j += 1
                while j + 1 < n and toks[j].kind == "op" and toks[j].val in ("/", ".") and (toks[j + 1].kind == "id" or (toks[j + 1].kind == "kw" and toks[j + 1].val == "str")):
                    parts.append(toks[j + 1].val)
                    j += 2
                uses.append((parts, t.line, t.col))
                i = j
                continue
        i += 1
    return uses


def _scan_public_types(toks):
    """Quick scan of top-level `type Name` declarations (public = not starting with `_`)."""
    types = set()
    depth = 0
    for i, t in enumerate(toks):
        if t.kind == "indent":
            depth += 1
        elif t.kind == "dedent":
            depth = max(0, depth - 1)
        elif depth == 0 and t.kind == "kw" and t.val == "type":
            if i + 1 < len(toks) and toks[i + 1].kind == "id":
                name = toks[i + 1].val
                if not name.startswith("_"):
                    types.add(name)
    return types


class Loader:
    def __init__(self, include_dirs=()):
        self.include_dirs = [Path(d).resolve() for d in include_dirs]
        self.loaded = {}       # key -> ModuleUnit
        self.pub_types = {}    # key -> set[str]
        self.loading = []      # stack of (key, display_name)
        self.used_tags = set()
        self.all_modules = []  # topological order (deps before importers)

    def _alloc_tag(self, parts):
        base = _sanitize_tag(parts)
        tag = base
        k = 2
        while tag in self.used_tags:
            tag = f"{base}_{k}"
            k += 1
        self.used_tags.add(tag)
        return tag

    def _resolve_file(self, parts, cur_dir, line, col):
        rel = Path(*parts).with_suffix(".ak")
        cand = cur_dir / rel
        if cand.is_file():
            return cand.resolve()
        for d in self.include_dirs:
            cand = d / rel
            if cand.is_file():
                return cand.resolve()
        joined = "/".join(parts)
        raise CompileError("U1", line, col, f"module not found: {joined}")

    def load_entry(self, src, path="<stdin>"):
        p = Path(path)
        if path != "<stdin>" and p.exists():
            key = str(p.resolve())
            cur_dir = p.resolve().parent
            disp = p.stem
        else:
            key = "<stdin>"
            cur_dir = Path.cwd()
            disp = "<stdin>"
        return self._load_source(src, path, key, "", cur_dir, disp)

    def _load_file(self, resolved_path, parts):
        key = str(resolved_path)
        if key in self.loaded:
            return self.loaded[key]
        disp = "/".join(parts)
        src = resolved_path.read_text(encoding="utf-8")
        tag = self._alloc_tag(parts)
        return self._load_source(src, str(resolved_path), key, tag, resolved_path.parent, disp)

    def _load_source(self, src, path, key, mtag, cur_dir, disp):
        self.loading.append((key, disp))
        try:
            toks = lex(src)
            top_uses = _scan_top_uses(toks)
            extra_types = set()
            imports = {}
            import_list = []

            for parts, line, col in top_uses:
                if len(parts) == 1 and parts[0] in CORE_NOOP_MODS:
                    continue
                target_path = self._resolve_file(parts, cur_dir, line, col)
                tkey = str(target_path)
                # Cycle check
                for idx, (lk, _) in enumerate(self.loading):
                    if lk == tkey:
                        chain = " -> ".join(d for _, d in self.loading[idx:]) + " -> " + "/".join(parts)
                        raise CompileError("U2", line, col, f"import cycle: {chain}")
                dep = self._load_file(target_path, parts)
                alias = parts[-1]
                imports[alias] = dep
                import_list.append((alias, dep, (line, col)))
                for tn in self.pub_types.get(dep.key, ()):
                    extra_types.add(tn)
                    extra_types.add(f"{alias}.{tn}")

            errors = []
            parser = Parser(toks, extra_types, errors, sigfile=False)
            prog = parser.parse_program()
            prog.path = path
            if errors:
                errors.sort(key=lambda e: (e.line, e.col))
                raise MultiError(errors)

            unit = ModuleUnit(key, mtag, path, prog, imports)
            unit.import_list = import_list
            # Tag AST items with owning module
            for it in prog.items:
                if isinstance(it, (A.FnDef, A.TypeDef)):
                    it.module = unit
            self.pub_types[key] = _scan_public_types(toks)
            self.loaded[key] = unit
            self.all_modules.append(unit)
            return unit
        finally:
            self.loading.pop()


def load_program(src, path="<stdin>", include_dirs=()):
    loader = Loader(include_dirs=include_dirs)
    root = loader.load_entry(src, path)
    return root, loader.all_modules
