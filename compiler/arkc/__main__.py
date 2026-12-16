"""CLI driver: `python -m arkc <build|check|emit-c> file.ak ...`."""
import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from . import compile_to_c
from .errors import CompileError
from .parser import MultiError


def find_cc():
    for cc in ("clang", "gcc"):
        p = shutil.which(cc)
        if p:
            return p
    return None


def report_errors(errs):
    for e in errs:
        print(str(e), file=sys.stderr)


def cmd_check(args):
    p = Path(args.file)
    if not p.is_file():
        print(f"I1@0:0 cannot read {args.file}", file=sys.stderr)
        return 1
    compile_to_c(p.read_text(), str(p), no_bounds=args.no_bounds, include_dirs=args.include or ())
    return 0


def cmd_emit_c(args):
    p = Path(args.file)
    if not p.is_file():
        print(f"I1@0:0 cannot read {args.file}", file=sys.stderr)
        return 1
    c_src, _ = compile_to_c(p.read_text(), str(p), no_bounds=args.no_bounds, include_dirs=args.include or ())
    if args.o:
        Path(args.o).write_text(c_src)
    else:
        sys.stdout.write(c_src)
    return 0


def cmd_build(args):
    p = Path(args.file)
    if not p.is_file():
        print(f"I1@0:0 cannot read {args.file}", file=sys.stderr)
        return 1
    c_src, libs = compile_to_c(p.read_text(), str(p), no_bounds=args.no_bounds, include_dirs=args.include or ())
    cc = args.cc or find_cc()
    if not cc:
        print("C1@0:0 no C compiler found", file=sys.stderr)
        return 1
    out = args.o or str(p.with_suffix(""))
    opt = "-Os" if args.small else "-O3"
    with tempfile.TemporaryDirectory(prefix="arkc_") as td:
        cfile = Path(td) / (p.stem + ".c")
        cfile.write_text(c_src)
        cmd = [cc, opt, "-std=c99", "-fwrapv", "-Wall", "-Wextra", str(cfile), "-o", out]
        if args.strip or args.small:
            cmd.append("-s")
        for lib in libs:
            cmd.append(f"-l{lib}")
        for lib in args.lib or []:
            cmd.append(f"-l{lib}")
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode != 0:
            msg = (r.stderr or r.stdout).strip().splitlines()[0] if (r.stderr or r.stdout).strip() else "C compile failed"
            print(f"C1@0:0 {msg}", file=sys.stderr)
            return 1
        if args.werror and r.stderr.strip():
            msg = r.stderr.strip().splitlines()[0]
            print(f"C1@0:0 {msg}", file=sys.stderr)
            return 1
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(prog="ark", description="ark compiler v0.2 (C99)")
    sub = ap.add_subparsers(dest="cmd", required=True)

    for name, fn in (("build", cmd_build), ("check", cmd_check), ("emit-c", cmd_emit_c)):
        sp = sub.add_parser(name)
        sp.add_argument("file", help="source .ak file")
        sp.add_argument("-I", dest="include", action="append", default=[], help="module search directory")
        sp.add_argument("--no-bounds", action="store_true", help="disable runtime bounds checks")
        if name in ("build", "emit-c"):
            sp.add_argument("-o", default=None, help="output path")
        if name == "build":
            sp.add_argument("--small", action="store_true", help="optimize for size (-Os -s)")
            sp.add_argument("--strip", action="store_true", help="strip symbols (-s)")
            sp.add_argument("--cc", default=None, help="C compiler binary")
            sp.add_argument("-l", dest="lib", action="append", help="link extra C library")
            sp.add_argument("--werror", action="store_true", help="fail on C compiler warnings")
        sp.set_defaults(func=fn)

    args = ap.parse_args(argv)
    try:
        return args.func(args)
    except MultiError as e:
        report_errors(e.errors)
        return 1
    except CompileError as e:
        report_errors([e])
        return 1
    except Exception as e:
        print(f"ICE@0:0 {type(e).__name__}: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
