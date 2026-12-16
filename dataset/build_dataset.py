#!/usr/bin/env python3
"""Deterministic, compiler-verified JSONL dataset builder for ark v0.2.

Generates:
  - dataset/ark_all.jsonl   (all verified examples)
  - dataset/ark_train.jsonl (~85% stratified split, grouped by source_case)
  - dataset/ark_eval.jsonl  (~15% stratified split, zero source_case leakage)

Every target ark program is compiled with `compiler/ark build --werror`.
Every error_repair diagnostic is captured live from `compiler/ark check`.
"""
from __future__ import annotations

import concurrent.futures
import json
import os
import random
import subprocess
import sys
import tempfile
from pathlib import Path

import tiktoken

ROOT = Path(__file__).resolve().parent.parent
DATASET_DIR = ROOT / "dataset"
ROSETTA_DIR = ROOT / "rosetta"
BENCH_DIR = ROOT / "benchmarks" / "cases"
SPEC_PATH = ROOT / "AGENT_SPEC.md"
ARK_BIN = str(ROOT / "compiler" / "ark")

SEED = 20261216

ENC_O200K = tiktoken.get_encoding("o200k_base")
ENC_CL100K = tiktoken.get_encoding("cl100k_base")


def count_tokens(text: str) -> tuple[int, int]:
    return (
        len(ENC_O200K.encode(text, disallowed_special=())),
        len(ENC_CL100K.encode(text, disallowed_special=())),
    )


def format_ark_files(files: list[tuple[str, str]]) -> str:
    """Format single-file or multi-file ark code cleanly without foreign comment syntax."""
    if len(files) == 1:
        _, code = files[0]
        return f"```ark\n{code.rstrip()}\n```"
    # Place non-main modules first (sorted), then main.ak last
    ordered = sorted([f for f in files if f[0] != "main.ak"], key=lambda x: x[0])
    ordered += [f for f in files if f[0] == "main.ak"]
    blocks = []
    for rel, code in ordered:
        blocks.append(f"File: `{rel}`\n```ark\n{code.rstrip()}\n```")
    return "\n\n".join(blocks)


def compile_ark_files(files: list[tuple[str, str]]) -> None:
    """Verify ark program compiles with `compiler/ark build --werror` (0 warnings)."""
    with tempfile.TemporaryDirectory(prefix="ark_ds_build_") as td_s:
        td = Path(td_s)
        entry = None
        for rel, code in files:
            p = td / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(code, encoding="utf-8")
            if rel == "main.ak":
                entry = p
        if entry is None:
            entry = td / files[0][0]
        out = td / "prog"
        r = subprocess.run(
            [ARK_BIN, "build", "--werror", str(entry), "-o", str(out)],
            capture_output=True,
            text=True,
            timeout=60,
        )
        if r.returncode != 0 or r.stderr.strip():
            raise RuntimeError(
                f"ark build --werror failed (rc={r.returncode}):\n"
                f"stderr={r.stderr}\nstdout={r.stdout}"
            )


def check_ark_error(files: list[tuple[str, str]], expected_code: str) -> str:
    """Run `compiler/ark check` on broken code and capture the exact 1-line diagnostic."""
    with tempfile.TemporaryDirectory(prefix="ark_ds_err_") as td_s:
        td = Path(td_s)
        entry = None
        for rel, code in files:
            p = td / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(code, encoding="utf-8")
            if rel == "main.ak":
                entry = p
        if entry is None:
            entry = td / files[0][0]
        r = subprocess.run(
            [ARK_BIN, "check", str(entry)],
            capture_output=True,
            text=True,
            timeout=30,
        )
        if r.returncode == 0:
            raise RuntimeError(f"Expected error {expected_code}, but ark check succeeded!")
        diag = r.stderr.strip()
        if not diag:
            raise RuntimeError(f"Expected diagnostic for {expected_code}, got empty stderr")
        lines = diag.splitlines()
        if len(lines) != 1:
            raise RuntimeError(f"Expected single-line diagnostic for {expected_code}, got:\n{diag}")
        if not lines[0].startswith(f"{expected_code}@"):
            raise RuntimeError(f"Expected code {expected_code}@..., got: {lines[0]}")
        return lines[0]


# Detailed task descriptions for the 10 benchmark cases
BENCH_TASKS: dict[str, str] = {
    "csv": (
        "Write an ark v0.2 CLI program that parses a CSV file (path from `args[1]`, defaulting to `\"data.csv\"`), "
        "splitting each line in place with support for quoted fields and doubled-quote `\"\"` escapes. "
        "Skip rows with fewer than 2 columns, count valid rows, sum the floating-point values in column 1 "
        "(defaulting to 0 on parse failure), and print `rows=<rows> sum=<sum:.2>`."
    ),
    "expr": (
        "Write an ark v0.2 program implementing a recursive-descent / precedence-climbing integer arithmetic "
        "expression parser supporting `+`, `-`, `*`, `/`, and parenthesized subexpressions. "
        "Evaluate `[\"1+2*3\", \"(1+2)*3\", \"10/(5-3)*4\", \"2*(3+4)*5-6\"]` and print `<expr> = <value>` for each."
    ),
    "fib": (
        "Write an ark v0.2 program computing 64-bit Fibonacci numbers with memoization in a `new [91]long` slice "
        "using `or=`, and print `fib(<n>)=<value>` for `n` in `[10, 50, 90]`."
    ),
    "files": (
        "Write an ark v0.2 CLI program taking two arguments (`args[1]` input path, `args[2]` output path; "
        "error with `\"usage: in out\"` if `args.len < 3`). Read the input file, write 1-based numbered lines "
        "(`\"{i + 1}: {line}\\n\"`) to the output file, and print `\"<lines> lines, <bytes> bytes\"`."
    ),
    "hashmap": (
        "Write an ark v0.2 program implementing a manual open-addressing hash table (`type Slot` and `type Map`) "
        "with 64-bit FNV-1a hashing and automatic doubling on >=50% load factor. Count occurrences of "
        "`[\"the\", \"cat\", \"sat\", \"on\", \"the\", \"mat\", \"the\", \"end\"]` and print `distinct=<len> the=<count>`."
    ),
    "json": (
        "Write an ark v0.2 program implementing a recursive-descent JSON validator/counter supporting objects, "
        "arrays, strings, signed integers, and identifier literals (`true`, `false`, `null`). Count total JSON values "
        "and sum all integer values. Test on a valid nested object and an invalid truncated array, printing "
        "`values=<n> sum=<sum>` or `invalid`."
    ),
    "lex": (
        "Write an ark v0.2 program defining a sum type `type Tok = Id str | Num int | Op str` and a lexer function "
        "that tokenizes `\"let x1 = 42 + y*(7-3)\"` into identifiers, integers, and single-character operators "
        "(skipping spaces). Print each token via `match` as `id <x>`, `num <v>`, or `op <c>`."
    ),
    "sort": (
        "Write an ark v0.2 program implementing in-place quicksort over a `new [100000]int` slice filled by a "
        "linear congruential generator (`x = x * 1103515245 + 12345`, `v = x >> 8` starting from `12345u`). "
        "Verify with `sorted(a)` (raising `err \"not sorted\"` if false) and print `sorted <min> <max>`."
    ),
    "tcp": (
        "Write an ark v0.2 TCP echo server that listens on `int(args[1]) else 7878`, uses `finally close(...)` "
        "for both listener and accepted client sockets, prints `listening on <port>`, and echoes received chunks "
        "converted in-place to uppercase via `upper`."
    ),
    "tree": (
        "Write an ark v0.2 program defining a binary search tree `type Node` (`key int`, `l *Node`, `r *Node`) "
        "with `insert`, `height`, and in-order `walk`. Inside a `scope`, insert `[50, 30, 70, 20, 40, 60, 80, 30]`, "
        "print keys in order, and print `height=<h>`."
    ),
}


# 29 real error_repair cases covering EVERY compiler error family:
# S1-S6, E1-E16, B1-B2, M1, X1, U1-U3
ERROR_REPAIR_CASES: list[dict] = [
    # --- Lexical & Syntax (S1-S6) ---
    {
        "slug": "S1_bad_char",
        "code": "S1",
        "family": "S",
        "broken": [("main.ak", "x = 10 @ 2\nprint x\n")],
        "fixed": [("main.ak", "x = 10 + 2\nprint x\n")],
    },
    {
        "slug": "S2_unterminated_string",
        "code": "S2",
        "family": "S",
        "broken": [("main.ak", 'msg = "hello world\nprint msg\n')],
        "fixed": [("main.ak", 'msg = "hello world"\nprint msg\n')],
    },
    {
        "slug": "S3_mixed_indent",
        "code": "S3",
        "family": "S",
        "broken": [("main.ak", "for i in 3\n\t print i\n")],
        "fixed": [("main.ak", "for i in 3\n print i\n")],
    },
    {
        "slug": "S4_empty_slice_literal",
        "code": "S4",
        "family": "S",
        "broken": [("main.ak", "xs = []\nxs.push(1)\nprint xs.len\n")],
        "fixed": [("main.ak", "xs []int\nxs.push(1)\nprint xs.len\n")],
    },
    {
        "slug": "S5_bad_escape",
        "code": "S5",
        "family": "S",
        "broken": [("main.ak", 's = "line1\\qline2"\nprint s\n')],
        "fixed": [("main.ak", 's = "line1\\nline2"\nprint s\n')],
    },
    {
        "slug": "S6_bad_number",
        "code": "S6",
        "family": "S",
        "broken": [("main.ak", "x = 0xFF\nprint x\n")],
        "fixed": [("main.ak", "x = 255\nprint x\n")],
    },
    # --- Semantic & Type Checking (E1-E16) ---
    {
        "slug": "E1_undefined_var",
        "code": "E1",
        "family": "E",
        "broken": [("main.ak", "total = 0\nfor i in 5\n totl += i\nprint total\n")],
        "fixed": [("main.ak", "total = 0\nfor i in 5\n total += i\nprint total\n")],
    },
    {
        "slug": "E2_type_mismatch",
        "code": "E2",
        "family": "E",
        "broken": [("main.ak", 'fn parse_port\n port int = "8080"\n port\nprint parse_port()\n')],
        "fixed": [("main.ak", 'fn parse_port\n port int = int("8080") else 80\n port\nprint parse_port()\n')],
    },
    {
        "slug": "E3_wrong_arg_count",
        "code": "E3",
        "family": "E",
        "broken": [("main.ak", "fn add(a int, b int) int = a + b\nprint add(7)\n")],
        "fixed": [("main.ak", "fn add(a int, b int) int = a + b\nprint add(7, 3)\n")],
    },
    {
        "slug": "E4_duplicate_fn",
        "code": "E4",
        "family": "E",
        "broken": [("main.ak", "fn score(x int) int = x * 2\nfn score(x int) int = x * 3\nprint score(4)\n")],
        "fixed": [("main.ak", "fn score(x int) int = x * 2\nfn triple(x int) int = x * 3\nprint score(4) + triple(4)\n")],
    },
    {
        "slug": "E5_call_non_function",
        "code": "E5",
        "family": "E",
        "broken": [("main.ak", "count = 5\nprint count()\n")],
        "fixed": [("main.ak", "count = 5\nprint count\n")],
    },
    {
        "slug": "E6_unknown_field",
        "code": "E6",
        "family": "E",
        "broken": [("main.ak", "type Point\n x int\n y int\np = Point{x: 3, y: 4}\nprint p.z\n")],
        "fixed": [("main.ak", "type Point\n x int\n y int\np = Point{x: 3, y: 4}\nprint p.x + p.y\n")],
    },
    {
        "slug": "E7_untyped_nil",
        "code": "E7",
        "family": "E",
        "broken": [("main.ak", "fn init\n xs = nil\ninit()\n")],
        "fixed": [("main.ak", "fn init\n xs []int = nil\n print xs.len\ninit()\n")],
    },
    {
        "slug": "E8_unhandled_fallible",
        "code": "E8",
        "family": "E",
        "broken": [("main.ak", 'n = int("42")\nprint n\n')],
        "fixed": [("main.ak", 'n = int("42")?\nprint n\n')],
    },
    {
        "slug": "E9_try_non_fallible",
        "code": "E9",
        "family": "E",
        "broken": [("main.ak", "fn double(x int) int = x * 2\nv = double(6)?\nprint v\n")],
        "fixed": [("main.ak", "fn double(x int) int = x * 2\nv = double(6)\nprint v\n")],
    },
    {
        "slug": "E10_bad_operands",
        "code": "E10",
        "family": "E",
        "broken": [("main.ak", 'x = "abc" - 1\nprint x\n')],
        "fixed": [("main.ak", 's = "abc"\nprint s.len - 1\n')],
    },
    {
        "slug": "E11_bad_ret_value",
        "code": "E11",
        "family": "E",
        "broken": [("main.ak", "fn positive(x int) int\n if x < 0 ret\n x\nprint positive(5)\n")],
        "fixed": [("main.ak", "fn positive(x int) int\n if x < 0 ret 0\n x\nprint positive(5)\n")],
    },
    {
        "slug": "E12_non_exhaustive_match",
        "code": "E12",
        "family": "E",
        "broken": [(
            "main.ak",
            "type Tok = Id str | Num int | End\nt = Num(7)\nmatch t\n Id s: print s\n Num n: print n\n",
        )],
        "fixed": [(
            "main.ak",
            'type Tok = Id str | Num int | End\nt = Num(7)\nmatch t\n Id s: print s\n Num n: print n\n End: print "end"\n',
        )],
    },
    {
        "slug": "E13_not_assignable",
        "code": "E13",
        "family": "E",
        "broken": [("main.ak", "xs = [1, 2, 3]\nxs.len = 10\nprint xs.len\n")],
        "fixed": [("main.ak", "xs = [1, 2, 3]\nxs.push(4)\nprint xs.len\n")],
    },
    {
        "slug": "E14_break_outside_loop",
        "code": "E14",
        "family": "E",
        "broken": [("main.ak", "x = 1\nif x > 0 break\nprint x\n")],
        "fixed": [("main.ak", "for i in 5\n if i == 3 break\n print i\n")],
    },
    {
        "slug": "E15_use_before_decl",
        "code": "E15",
        "family": "E",
        "broken": [("main.ak", "y = x + 1\nx = 10\nprint y\n")],
        "fixed": [("main.ak", "x = 10\ny = x + 1\nprint y\n")],
    },
    {
        "slug": "E16_else_nothing_to_catch",
        "code": "E16",
        "family": "E",
        "broken": [("main.ak", "fn square(x int) int = x * x\nv = square(4) else 0\nprint v\n")],
        "fixed": [("main.ak", "fn square(x int) int = x * x\nv = square(4)\nprint v\n")],
    },
    # --- Static Bounds (B1-B2) ---
    {
        "slug": "B1_const_index_oob",
        "code": "B1",
        "family": "B",
        "broken": [("main.ak", "a [3]int\na[3] = 9\nprint a[0]\n")],
        "fixed": [("main.ak", "a [3]int\na[2] = 9\nprint a[2]\n")],
    },
    {
        "slug": "B2_inverted_slice",
        "code": "B2",
        "family": "B",
        "broken": [("main.ak", 's = "abcdef"\nprint s[4..2]\n')],
        "fixed": [("main.ak", 's = "abcdef"\nprint s[2..4]\n')],
    },
    # --- Memory & Arenas (M1) ---
    {
        "slug": "M1_arena_escape",
        "code": "M1",
        "family": "M",
        "broken": [("main.ak", "saved []int\nscope\n tmp = new [4]int\n tmp[0] = 42\n saved = tmp\nprint saved[0]\n")],
        "fixed": [("main.ak", "saved = 0\nscope\n tmp = new [4]int\n tmp[0] = 42\n saved = tmp[0]\nprint saved\n")],
    },
    # --- FFI (X1) ---
    {
        "slug": "X1_bad_extern_abi",
        "code": "X1",
        "family": "X",
        "broken": [("main.ak", 'extern "Rust" "m"\n fn sqrt(x real) real\nprint 1\n')],
        "fixed": [("main.ak", 'extern "C" "m"\n fn sqrt(x real) real\nprint "{sqrt(9.0):.2}"\n')],
    },
    # --- Modules (U1-U3) ---
    {
        "slug": "U1_missing_module",
        "code": "U1",
        "family": "U",
        "broken": [
            ("mathutil.ak", "fn cube(x int) int = x * x * x\n"),
            ("main.ak", "use math_missing\nprint math_missing.cube(3)\n"),
        ],
        "fixed": [
            ("mathutil.ak", "fn cube(x int) int = x * x * x\n"),
            ("main.ak", "use mathutil\nprint mathutil.cube(3)\n"),
        ],
    },
    {
        "slug": "U2_import_cycle",
        "code": "U2",
        "family": "U",
        "broken": [
            ("a.ak", "use b\nfn fa(x int) int = x + 1\n"),
            ("b.ak", "use a\nfn fb(x int) int = a.fa(x) * 2\n"),
            ("main.ak", "use b\nprint b.fb(4)\n"),
        ],
        "fixed": [
            ("a.ak", "fn fa(x int) int = x + 1\n"),
            ("b.ak", "use a\nfn fb(x int) int = a.fa(x) * 2\n"),
            ("main.ak", "use b\nprint b.fb(4)\n"),
        ],
    },
    {
        "slug": "U3_private_symbol",
        "code": "U3",
        "family": "U",
        "broken": [
            ("secret.ak", "fn _helper(x int) int = x * 10\nfn compute(x int) int = _helper(x) + 1\n"),
            ("main.ak", "use secret\nprint secret._helper(5)\n"),
        ],
        "fixed": [
            ("secret.ak", "fn _helper(x int) int = x * 10\nfn compute(x int) int = _helper(x) + 1\n"),
            ("main.ak", "use secret\nprint secret.compute(5)\n"),
        ],
    },
]


def load_rosetta_cases() -> list[dict]:
    cases = []
    for d in sorted(ROSETTA_DIR.iterdir()):
        cj = d / "case.json"
        if not cj.is_file():
            continue
        meta = json.loads(cj.read_text(encoding="utf-8"))
        ak_paths = sorted(d.rglob("*.ak"))
        ak_files = [(str(p.relative_to(d)), p.read_text(encoding="utf-8")) for p in ak_paths]
        c_code = (d / "main.c").read_text(encoding="utf-8")
        rs_code = (d / "main.rs").read_text(encoding="utf-8")

        multi = len(ak_files) > 1
        file_list = ", ".join(f"`{rel}`" for rel, _ in ak_files)
        extra = ""
        if multi:
            extra = (
                f"\nOrganize the solution across these module files: {file_list}. "
                "Output each file with a `File: `<path>`` header followed by an `ark` fenced code block."
            )
        feats = ", ".join(meta.get("features", []))
        args_desc = meta.get("args", [])
        args_note = f"\nExpected CLI invocation arguments pattern: {args_desc}." if args_desc else ""
        task_prompt = (
            f"Write a standalone ark v0.2 program for `{meta['name']}` ({meta.get('category', 'general')}): "
            f"{meta['description']}.\n"
            f"Key features to use: {feats}.{args_note}{extra}\n"
            "Ensure the code compiles cleanly with `ark build --werror`."
        )
        cases.append({
            "source_case": f"rosetta/{d.name}",
            "group": "rosetta_multi" if multi else "rosetta_single",
            "slug": f"rosetta_{d.name}",
            "task_prompt": task_prompt,
            "ak_files": ak_files,
            "c_code": c_code,
            "rs_code": rs_code,
            "multi_file": multi,
        })
    return cases


def load_bench_cases() -> list[dict]:
    cases = []
    for d in sorted(BENCH_DIR.iterdir()):
        if not d.is_dir():
            continue
        name = d.name
        ak_p = d / f"{name}.ak"
        c_p = d / f"{name}.c"
        rs_p = d / f"{name}.rs"
        if not (ak_p.is_file() and c_p.is_file() and rs_p.is_file()):
            continue
        cases.append({
            "source_case": f"benchmarks/{name}",
            "group": "benchmarks",
            "slug": f"bench_{name}",
            "task_prompt": BENCH_TASKS[name] + "\nEnsure the code compiles cleanly with `ark build --werror`.",
            "ak_files": [("main.ak", ak_p.read_text(encoding="utf-8"))],
            "c_code": c_p.read_text(encoding="utf-8"),
            "rs_code": rs_p.read_text(encoding="utf-8"),
            "multi_file": False,
        })
    return cases


def make_record(
    rec_id: str,
    kind: str,
    source_case: str,
    system_msg: str,
    user_msg: str,
    assistant_msg: str,
    multi_file: bool,
    extra_meta: dict | None = None,
) -> dict:
    messages = [
        {"role": "system", "content": system_msg},
        {"role": "user", "content": user_msg},
        {"role": "assistant", "content": assistant_msg},
    ]
    tot_o200k = 0
    tot_cl100k = 0
    for m in messages:
        o, c = count_tokens(m["content"])
        tot_o200k += o
        tot_cl100k += c
    asst_o200k, asst_cl100k = count_tokens(assistant_msg)
    meta = {
        "tokens_o200k": tot_o200k,
        "tokens_cl100k": tot_cl100k,
        "assistant_tokens_o200k": asst_o200k,
        "assistant_tokens_cl100k": asst_cl100k,
        "multi_file": multi_file,
        "verified": True,
    }
    if extra_meta:
        meta.update(extra_meta)
    return {
        "id": rec_id,
        "kind": kind,
        "source_case": source_case,
        "messages": messages,
        "meta": meta,
    }


def build_all() -> tuple[list[dict], list[dict], list[dict]]:
    spec_text = SPEC_PATH.read_text(encoding="utf-8").strip()
    spec_o200k, spec_cl100k = count_tokens(SPEC_PATH.read_text(encoding="utf-8"))
    if spec_o200k >= 1500 or spec_cl100k >= 1500:
        raise RuntimeError(
            f"AGENT_SPEC.md exceeds 1500-token budget: o200k={spec_o200k}, cl100k={spec_cl100k}"
        )

    system_msg = (
        "You are an expert ark v0.2 programmer. Follow the specification below strictly and "
        "return complete, valid ark code that compiles cleanly with `ark build --werror`.\n\n"
        + spec_text
    )

    all_cases = load_rosetta_cases() + load_bench_cases()
    assert len(all_cases) == 30, f"Expected 30 source cases (20 rosetta + 10 bench), got {len(all_cases)}"

    records: list[dict] = []

    # 1. Verify all 30 source cases + 29 error_repair fixes in parallel
    workers = min(8, max(2, os.cpu_count() or 4))
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
        case_futs = [ex.submit(compile_ark_files, c["ak_files"]) for c in all_cases]
        err_check_futs = [ex.submit(check_ark_error, ec["broken"], ec["code"]) for ec in ERROR_REPAIR_CASES]
        err_build_futs = [ex.submit(compile_ark_files, ec["fixed"]) for ec in ERROR_REPAIR_CASES]
        for fut in case_futs:
            fut.result()
        err_diags = [fut.result() for fut in err_check_futs]
        for fut in err_build_futs:
            fut.result()

    # Emit task_to_ark, c_to_ark, rust_to_ark
    for case in all_cases:
        asst = format_ark_files(case["ak_files"])
        multi = case["multi_file"]
        multi_note = ""
        if multi:
            flist = ", ".join(f"`{rel}`" for rel, _ in case["ak_files"])
            multi_note = (
                f" Structure the ark solution into modules ({flist}), "
                "using a `File: `<path>`` header before each `ark` fenced code block."
            )

        # A. task_to_ark
        records.append(make_record(
            rec_id=f"task_to_ark__{case['slug']}",
            kind="task_to_ark",
            source_case=case["source_case"],
            system_msg=system_msg,
            user_msg=case["task_prompt"],
            assistant_msg=asst,
            multi_file=multi,
            extra_meta={"split_group": case["group"]},
        ))

        # B. c_to_ark
        c_prompt = (
            f"Translate the following C99 program (`{case['source_case']}`) into idiomatic ark v0.2 "
            f"that compiles cleanly with `ark build --werror` and preserves exact behavior.{multi_note}\n\n"
            f"```c\n{case['c_code'].rstrip()}\n```"
        )
        records.append(make_record(
            rec_id=f"c_to_ark__{case['slug']}",
            kind="c_to_ark",
            source_case=case["source_case"],
            system_msg=system_msg,
            user_msg=c_prompt,
            assistant_msg=asst,
            multi_file=multi,
            extra_meta={"split_group": case["group"]},
        ))

        # C. rust_to_ark
        rs_prompt = (
            f"Translate the following Rust program (`{case['source_case']}`) into idiomatic ark v0.2 "
            f"that compiles cleanly with `ark build --werror` and preserves exact behavior.{multi_note}\n\n"
            f"```rust\n{case['rs_code'].rstrip()}\n```"
        )
        records.append(make_record(
            rec_id=f"rust_to_ark__{case['slug']}",
            kind="rust_to_ark",
            source_case=case["source_case"],
            system_msg=system_msg,
            user_msg=rs_prompt,
            assistant_msg=asst,
            multi_file=multi,
            extra_meta={"split_group": case["group"]},
        ))

    # 2. D. error_repair (>= 25 real compiler error pairs)
    for ec, diag in zip(ERROR_REPAIR_CASES, err_diags):
        multi = len(ec["fixed"]) > 1 or len(ec["broken"]) > 1
        broken_md = format_ark_files(ec["broken"])
        fixed_md = format_ark_files(ec["fixed"])
        multi_note = (
            " Preserve the multi-file `File: `<path>`` structure in your response."
            if multi else ""
        )
        user_msg = (
            f"Fix the following ark v0.2 program so it compiles cleanly with `ark build --werror`.{multi_note}\n\n"
            f"Broken code:\n{broken_md}\n\n"
            f"Compiler diagnostic (`ark check`):\n```\n{diag}\n```"
        )
        records.append(make_record(
            rec_id=f"error_repair__{ec['slug']}",
            kind="error_repair",
            source_case=f"error/{ec['slug']}",
            system_msg=system_msg,
            user_msg=user_msg,
            assistant_msg=fixed_md,
            multi_file=multi,
            extra_meta={"error_code": ec["code"], "error_family": ec["family"], "split_group": f"err_{ec['family']}"},
        ))

    # 3. Deterministic stratified split (~85% train / ~15% eval), grouped by source_case (zero leakage)
    rng = random.Random(SEED)
    eval_cases: set[str] = set()

    # Stratify program source_cases: 2 from rosetta_single (18), 1 from rosetta_multi (2), 1 from benchmarks (10) -> 4/30 cases (12/90 recs)
    rosetta_single = sorted(c["source_case"] for c in all_cases if c["group"] == "rosetta_single")
    rosetta_multi = sorted(c["source_case"] for c in all_cases if c["group"] == "rosetta_multi")
    bench_cases = sorted(c["source_case"] for c in all_cases if c["group"] == "benchmarks")

    eval_cases.update(rng.sample(rosetta_single, 2))
    eval_cases.update(rng.sample(rosetta_multi, 1))
    eval_cases.update(rng.sample(bench_cases, 1))

    # Stratify error_repair source_cases: 5/29 (~17.2%) across S, E (2), B/M/X, U
    err_s = sorted(f"error/{ec['slug']}" for ec in ERROR_REPAIR_CASES if ec["family"] == "S")
    err_e = sorted(f"error/{ec['slug']}" for ec in ERROR_REPAIR_CASES if ec["family"] == "E")
    err_bmx = sorted(f"error/{ec['slug']}" for ec in ERROR_REPAIR_CASES if ec["family"] in ("B", "M", "X"))
    err_u = sorted(f"error/{ec['slug']}" for ec in ERROR_REPAIR_CASES if ec["family"] == "U")

    eval_cases.update(rng.sample(err_s, 1))
    eval_cases.update(rng.sample(err_e, 2))
    eval_cases.update(rng.sample(err_bmx, 1))
    eval_cases.update(rng.sample(err_u, 1))

    train_records = []
    eval_records = []
    for rec in records:
        # Remove internal split helper key before writing
        rec["meta"].pop("split_group", None)
        if rec["source_case"] in eval_cases:
            eval_records.append(rec)
        else:
            train_records.append(rec)

    return records, train_records, eval_records


def write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")


def main() -> int:
    all_recs, train_recs, eval_recs = build_all()
    write_jsonl(DATASET_DIR / "ark_all.jsonl", all_recs)
    write_jsonl(DATASET_DIR / "ark_train.jsonl", train_recs)
    write_jsonl(DATASET_DIR / "ark_eval.jsonl", eval_recs)

    by_kind: dict[str, int] = {}
    for r in all_recs:
        by_kind[r["kind"]] = by_kind.get(r["kind"], 0) + 1

    print(f"Built dataset successfully in {DATASET_DIR}:")
    print(f"  ark_all.jsonl  : {len(all_recs)} records")
    print(f"  ark_train.jsonl: {len(train_recs)} records ({len(train_recs)/len(all_recs)*100:.1f}%)")
    print(f"  ark_eval.jsonl : {len(eval_recs)} records ({len(eval_recs)/len(all_recs)*100:.1f}%)")
    print(f"  by kind        : {by_kind}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
