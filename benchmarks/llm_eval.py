#!/usr/bin/env python3
"""Reproducible LLM code-generation benchmark: ark v0.1 vs C99 vs Rust.

Evaluates 5 fresh tasks (rle, wordfreq, matrix, ini, stats) across C, Rust, and ark
using `agy -p` in an isolated empty temp directory (no repo access, no tool use),
with real compilation, execution, and iterative error feedback (up to MAX_ITERS=5).
"""
from __future__ import annotations

import argparse
import concurrent.futures
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path

import tiktoken

ROOT = Path(__file__).resolve().parent.parent
SPEC_PATH = ROOT / "spec" / "LLM_GUIDE.md"
RESULTS_DIR = ROOT / "benchmarks" / "llm_eval_results"
ARK_BIN = ROOT / "compiler" / "ark"
RUSTC_BIN = Path(shutil.which("rustc") or (Path.home() / ".cache" / "rust" / "bin" / "rustc"))
GCC_BIN = Path("gcc")

MODEL = "gemini-4-hydrogen-high"
MAX_ITERS = 5
LLM_TIMEOUT = 120
LLM_RETRIES = 2
RUN_TIMEOUT = 10

ENC_O200K = tiktoken.get_encoding("o200k_base")
ENC_CL100K = tiktoken.get_encoding("cl100k_base")


def count_tokens(text: str) -> dict[str, int]:
    return {
        "o200k": len(ENC_O200K.encode(text)),
        "cl100k": len(ENC_CL100K.encode(text)),
    }


@dataclass(frozen=True)
class Task:
    name: str
    prompt: str
    files: dict[str, str]  # filename -> content
    args: list[str]        # CLI args referencing filenames in `files`
    expected: str          # exact expected stdout


TASKS: list[Task] = [
    Task(
        name="rle",
        prompt=(
            "Write a standalone CLI program for Run-Length Encoding (RLE) and Decoding.\n"
            "- Read the input file path from command-line argument 1 (`argv[1]` / `args[1]`).\n"
            "- The file contains a single line of ASCII letters (`A-Z`, `a-z`); strip any trailing `\\r` or `\\n`.\n"
            "- Encode consecutive runs of identical letters as `<count><letter>` (always include the count, even for 1; empty input encodes to empty string).\n"
            "- Decode the encoded string back into the original string (counts may have multiple digits, e.g. `10I`).\n"
            "- Compare the decoded string with the original string (`OK` if equal, `FAIL` otherwise).\n"
            "- Print exactly one line to stdout: `<encoded> <length_of_encoded> <OK|FAIL>`.\n\n"
            "Example input file:\n"
            "AAABBC\n\n"
            "Example stdout:\n"
            "3A2B1C 6 OK"
        ),
        files={"input.txt": "AAAAABBBCCDDDDDDDEFFFFFFFFFGGHIIIIIIIIIIJJ\n"},
        args=["input.txt"],
        expected="5A3B2C7D1E9F2G1H10I2J 21 OK\n",
    ),
    Task(
        name="wordfreq",
        prompt=(
            "Write a standalone CLI program that counts word frequencies in a text file.\n"
            "- Read the input file path from command-line argument 1 (`argv[1]` / `args[1]`).\n"
            "- A word is a maximal contiguous sequence of ASCII alphanumeric characters (`A-Z`, `a-z`, `0-9`). Any other byte separates words.\n"
            "- Normalize words to lowercase ASCII (`A-Z` -> `a-z`).\n"
            "- Count occurrences of each distinct word.\n"
            "- Sort distinct words by frequency descending; break ties in ascending ASCII lexicographical order.\n"
            "- Print the top 5 words (or fewer if fewer than 5 distinct words exist), one per line: `<word> <count>`.\n\n"
            "Example input file:\n"
            "The cat, and the DOG! Cat cat.\n\n"
            "Example stdout:\n"
            "cat 3\n"
            "the 2\n"
            "and 1\n"
            "dog 1"
        ),
        files={
            "input.txt": (
                "Alpha beta GAMMA! alpha, delta; beta: alpha.\n"
                "Epsilon zeta alpha? BETA gamma! delta, delta.\n"
                "theta 123 123 123 123 eta alpha-gamma beta.\n"
            )
        },
        args=["input.txt"],
        expected="alpha 5\n123 4\nbeta 4\ndelta 3\ngamma 3\n",
    ),
    Task(
        name="matrix",
        prompt=(
            "Write a standalone CLI program that squares an N x N integer matrix and computes its trace.\n"
            "- Read the input file path from command-line argument 1 (`argv[1]` / `args[1]`).\n"
            "- Line 1 contains integer `N` (`1 <= N <= 64`).\n"
            "- The next `N` lines each contain `N` whitespace-separated signed integers representing matrix `M`.\n"
            "- Compute the matrix product `P = M * M` using 64-bit signed integers, and compute `trace = sum(P[i][i] for i in 0..N)`.\n"
            "- Print `N` lines with the rows of `P` (integers separated by a single space, no trailing space), followed by one line: `trace=<value>`.\n\n"
            "Example input file:\n"
            "2\n"
            "1 2\n"
            "3 4\n\n"
            "Example stdout:\n"
            "7 10\n"
            "15 22\n"
            "trace=29"
        ),
        files={
            "input.txt": (
                "4\n"
                "1 -2 3 0\n"
                "4 5 -1 2\n"
                "0 3 2 -4\n"
                "-3 1 0 2\n"
            )
        },
        args=["input.txt"],
        expected=(
            "-7 -3 11 -16\n"
            "18 16 5 18\n"
            "24 17 1 -10\n"
            "-5 13 -10 6\n"
            "trace=16\n"
        ),
    ),
    Task(
        name="ini",
        prompt=(
            "Write a standalone CLI program that parses a simple INI file and answers section.key queries.\n"
            "- Command-line argument 1 (`argv[1]` / `args[1]`): path to INI file.\n"
            "- Command-line argument 2 (`argv[2]` / `args[2]`): path to queries file (one `section.key` per non-empty line).\n"
            "- INI parsing rules:\n"
            "  - Trim leading/trailing ASCII whitespace (` `, `\\t`, `\\r`, `\\n`) on every line.\n"
            "  - Ignore empty lines and comment lines starting with `#`.\n"
            "  - A line `[name]` sets the current section (trim whitespace around `name` inside brackets).\n"
            "  - A line `key = value` splits on the FIRST `=`, trims whitespace around `key` and `value`, and stores `(current_section, key) -> value` (later duplicate keys overwrite earlier ones).\n"
            "- For each non-empty trimmed query `sec.key` in the queries file, print `sec.key=<value>` if found, else `sec.key=MISSING`.\n\n"
            "Example INI:\n"
            "# config\n"
            "[db]\n"
            "host = localhost\n"
            "port = 5432\n\n"
            "Example queries:\n"
            "db.host\n"
            "db.user\n\n"
            "Example stdout:\n"
            "db.host=localhost\n"
            "db.user=MISSING"
        ),
        files={
            "config.ini": (
                "# Global comment\n"
                "[server]\n"
                "host = 127.0.0.1\n"
                "port = 8080\n"
                "port = 9090\n"
                "\n"
                "[auth]\n"
                "# Token contains equals signs\n"
                "token = abc=def=123\n"
                "enabled = true\n"
            ),
            "queries.txt": (
                "server.host\n"
                "server.port\n"
                "server.timeout\n"
                "auth.token\n"
                "auth.enabled\n"
                "cache.size\n"
            ),
        },
        args=["config.ini", "queries.txt"],
        expected=(
            "server.host=127.0.0.1\n"
            "server.port=9090\n"
            "server.timeout=MISSING\n"
            "auth.token=abc=def=123\n"
            "auth.enabled=true\n"
            "cache.size=MISSING\n"
        ),
    ),
    Task(
        name="stats",
        prompt=(
            "Write a standalone CLI program that computes summary statistics over numbers in a file.\n"
            "- Read the input file path from command-line argument 1 (`argv[1]` / `args[1]`).\n"
            "- The file contains one floating-point number per non-empty line (trim leading/trailing whitespace; ignore blank lines).\n"
            "- Compute count `n`, `min`, `max`, arithmetic `mean`, and `median` (middle value if `n` is odd; average of the two middle values if `n` is even).\n"
            "- Print exactly one line with all floating-point values formatted to 2 decimal places:\n"
            "  `n=<n> min=<min> max=<max> mean=<mean> median=<median>`\n\n"
            "Example input file:\n"
            "10\n"
            "2.5\n"
            "7.5\n"
            "4\n\n"
            "Example stdout:\n"
            "n=4 min=2.50 max=10.00 mean=6.00 median=5.75"
        ),
        files={
            "nums.txt": (
                "12.5\n"
                "-3.5\n"
                "7.0\n"
                "\n"
                "2.0\n"
                "18.5\n"
                "-1.5\n"
                "4.0\n"
                "9.5\n"
                "0.5\n"
                "6.0\n"
            )
        },
        args=["nums.txt"],
        expected="n=10 min=-3.50 max=18.50 mean=5.50 median=5.00\n",
    ),
]

LANG_INFO = {
    "c": {
        "display": "C99",
        "ext": "c",
        "fence": "c",
        "compile_hint": "Compiled with `gcc -O3 -std=c99 -D_POSIX_C_SOURCE=200809L -Wall -Wextra -o bin prog.c -lm`.",
    },
    "rs": {
        "display": "Rust",
        "ext": "rs",
        "fence": "rust",
        "compile_hint": "Compiled with `rustc -O -o bin prog.rs` (standard library only, no external crates).",
    },
    "ak": {
        "display": "ark",
        "ext": "ak",
        "fence": "ark",
        "compile_hint": "Compiled with `ark build --werror prog.ak -o bin` (ark v0.2; follow the Spec Card strictly).",
    },
}

NO_TOOLS_INSTR = (
    "IMPORTANT: Do NOT use any tools, do NOT read or write files, do NOT run commands. "
    "Reply ONLY with a single fenced code block containing the complete, self-contained source code and nothing else."
)


def build_initial_prompt(task: Task, lang: str, spec_text: str) -> str:
    info = LANG_INFO[lang]
    parts: list[str] = []
    if lang == "ak":
        parts.append(spec_text.strip())
        parts.append("\n---\n")
    parts.append(f"Language: {info['display']}\n{info['compile_hint']}\n")
    parts.append(f"Task ({task.name}):\n{task.prompt}\n")
    parts.append(f"\n{NO_TOOLS_INSTR}")
    return "\n".join(parts)


def build_retry_prompt(
    task: Task,
    lang: str,
    spec_text: str,
    prev_code: str,
    feedback: str,
    attempt: int,
) -> str:
    info = LANG_INFO[lang]
    parts: list[str] = []
    if lang == "ak":
        parts.append(spec_text.strip())
        parts.append("\n---\n")
    parts.append(f"Language: {info['display']}\n{info['compile_hint']}\n")
    parts.append(f"Task ({task.name}):\n{task.prompt}\n")
    parts.append(
        f"Your previous attempt (#{attempt - 1}) failed.\n"
        f"Previous code:\n```{info['fence']}\n{prev_code.rstrip()}\n```\n\n"
        f"Error / test feedback:\n```\n{feedback.strip()}\n```\n\n"
        f"Fix the issue and return the complete corrected source code.\n"
        f"{NO_TOOLS_INSTR}"
    )
    return "\n".join(parts)


def extract_code(response: str) -> str:
    """Extract code from a fenced markdown code block; fallback to stripped text."""
    blocks = re.findall(r"```[a-zA-Z0-9_+-]*[ \t]*\r?\n(.*?)```", response, flags=re.S)
    if blocks:
        # Prefer the last non-empty block (or longest if multiple)
        non_empty = [b for b in blocks if b.strip()]
        if non_empty:
            return non_empty[-1].rstrip() + "\n"
    return response.strip() + "\n"


def call_llm(prompt: str, model: str = MODEL) -> tuple[str, float]:
    """Invoke `agy -p` inside an empty temp directory with retry on transient errors."""
    last_err = ""
    for retry in range(LLM_RETRIES + 1):
        t0 = time.monotonic()
        with tempfile.TemporaryDirectory(prefix="agy_eval_") as empty_dir:
            try:
                proc = subprocess.run(
                    [
                        "agy",
                        "-p",
                        prompt,
                        "--model",
                        model,
                        "--disable-slash-commands",
                        "--output-format",
                        "text",
                    ],
                    cwd=empty_dir,
                    capture_output=True,
                    text=True,
                    timeout=LLM_TIMEOUT,
                )
            except subprocess.TimeoutExpired:
                last_err = f"timeout after {LLM_TIMEOUT}s"
                time.sleep(2 * (retry + 1))
                continue
        dt = time.monotonic() - t0
        if proc.returncode == 0 and proc.stdout.strip():
            return proc.stdout, dt
        last_err = f"rc={proc.returncode} stderr={proc.stderr.strip()[:400]}"
        time.sleep(2 * (retry + 1))
    raise RuntimeError(f"agy failed after {LLM_RETRIES + 1} attempts: {last_err}")


def compile_code(lang: str, src_path: Path, bin_path: Path, tmpdir: Path) -> tuple[bool, str]:
    if lang == "c":
        cmd = [
            str(GCC_BIN),
            "-O3",
            "-std=c99",
            "-D_POSIX_C_SOURCE=200809L",
            "-Wall",
            "-Wextra",
            "-o",
            str(bin_path),
            str(src_path),
            "-lm",
        ]
    elif lang == "rs":
        cmd = [str(RUSTC_BIN), "-O", "-o", str(bin_path), str(src_path)]
    elif lang == "ak":
        cmd = [str(ARK_BIN), "build", "--werror", str(src_path), "-o", str(bin_path)]
    else:
        raise ValueError(f"Unknown lang: {lang}")

    proc = subprocess.run(cmd, cwd=tmpdir, capture_output=True, text=True, timeout=60)
    combined = (proc.stdout + ("\n" if proc.stdout and proc.stderr else "") + proc.stderr).strip()
    # Normalize tmpdir path out of error text for fair token accounting
    combined = combined.replace(str(tmpdir) + "/", "").replace(str(tmpdir), ".")
    if proc.returncode != 0:
        return False, combined or f"compiler exited with code {proc.returncode}"
    return True, combined


def run_binary(bin_path: Path, task: Task, tmpdir: Path) -> tuple[bool, str, str]:
    """Run compiled binary on task inputs. Returns (passed, feedback, stdout)."""
    for fname, content in task.files.items():
        (tmpdir / fname).write_text(content, encoding="utf-8")
    arg_paths = [str(tmpdir / a) for a in task.args]
    try:
        proc = subprocess.run(
            [str(bin_path), *arg_paths],
            cwd=tmpdir,
            capture_output=True,
            text=True,
            timeout=RUN_TIMEOUT,
        )
    except subprocess.TimeoutExpired:
        return False, f"Runtime timeout after {RUN_TIMEOUT}s", ""

    if proc.returncode != 0:
        err_out = (proc.stderr or proc.stdout).strip()[:1500]
        return False, f"Runtime error (exit code {proc.returncode}):\n{err_out}", proc.stdout

    actual = proc.stdout
    expected = task.expected
    if actual == expected:
        return True, "", actual

    # Check normalized trailing whitespace per line as secondary comparison,
    # but keep exact match as the primary check; only accept if line-by-line identical after rstrip.
    act_norm = "\n".join(l.rstrip() for l in actual.splitlines()) + ("\n" if actual.splitlines() else "")
    exp_norm = "\n".join(l.rstrip() for l in expected.splitlines()) + ("\n" if expected.splitlines() else "")
    if act_norm == exp_norm:
        return True, "", actual

    diff_msg = (
        "Output mismatch:\n"
        f"Expected:\n{expected.rstrip()}\n"
        f"Actual:\n{actual.rstrip()[:1500]}"
    )
    return False, diff_msg, actual


def evaluate_pair(task: Task, lang: str, spec_text: str, model: str = MODEL) -> dict:
    ext = LANG_INFO[lang]["ext"]
    attempts: list[dict] = []
    total_out = {"o200k": 0, "cl100k": 0}
    total_raw = {"o200k": 0, "cl100k": 0}
    total_err = {"o200k": 0, "cl100k": 0}
    passed = False
    final_code = ""
    binary_bytes: int | None = None
    feedback = ""
    prev_code = ""

    for it in range(1, MAX_ITERS + 1):
        if it == 1:
            prompt = build_initial_prompt(task, lang, spec_text)
        else:
            prompt = build_retry_prompt(task, lang, spec_text, prev_code, feedback, it)

        raw_resp, llm_sec = call_llm(prompt, model=model)
        code = extract_code(raw_resp)
        code_toks = count_tokens(code)
        raw_toks = count_tokens(raw_resp)
        total_out["o200k"] += code_toks["o200k"]
        total_out["cl100k"] += code_toks["cl100k"]
        total_raw["o200k"] += raw_toks["o200k"]
        total_raw["cl100k"] += raw_toks["cl100k"]

        with tempfile.TemporaryDirectory(prefix=f"eval_{task.name}_{lang}_") as td:
            tmpdir = Path(td)
            src_path = tmpdir / f"prog.{ext}"
            bin_path = tmpdir / "bin"
            src_path.write_text(code, encoding="utf-8")

            ok_compile, compile_msg = compile_code(lang, src_path, bin_path, tmpdir)
            if not ok_compile:
                err_msg = compile_msg[:3000]
                err_toks = count_tokens(err_msg)
                total_err["o200k"] += err_toks["o200k"]
                total_err["cl100k"] += err_toks["cl100k"]
                attempts.append({
                    "iter": it,
                    "stage": "compile_error",
                    "llm_sec": round(llm_sec, 2),
                    "code_tokens": code_toks,
                    "raw_tokens": raw_toks,
                    "error_tokens": err_toks,
                    "error": err_msg,
                    "code": code,
                })
                prev_code = code
                feedback = err_msg
                final_code = code
                continue

            ok_run, run_msg, stdout = run_binary(bin_path, task, tmpdir)
            if not ok_run:
                err_msg = run_msg[:3000]
                err_toks = count_tokens(err_msg)
                total_err["o200k"] += err_toks["o200k"]
                total_err["cl100k"] += err_toks["cl100k"]
                attempts.append({
                    "iter": it,
                    "stage": "runtime_or_output_error",
                    "llm_sec": round(llm_sec, 2),
                    "code_tokens": code_toks,
                    "raw_tokens": raw_toks,
                    "error_tokens": err_toks,
                    "compile_warnings": compile_msg,
                    "error": err_msg,
                    "stdout": stdout[:1500],
                    "code": code,
                })
                prev_code = code
                feedback = err_msg
                final_code = code
                continue

            # Passed!
            passed = True
            final_code = code
            binary_bytes = bin_path.stat().st_size
            attempts.append({
                "iter": it,
                "stage": "passed",
                "llm_sec": round(llm_sec, 2),
                "code_tokens": code_toks,
                "raw_tokens": raw_toks,
                "error_tokens": {"o200k": 0, "cl100k": 0},
                "compile_warnings": compile_msg,
                "stdout": stdout,
                "code": code,
            })
            break

    final_toks = count_tokens(final_code) if final_code else {"o200k": 0, "cl100k": 0}
    res = {
        "task": task.name,
        "lang": lang,
        "pass_at_1": passed and len(attempts) == 1,
        "passed": passed,
        "iters": len(attempts),
        "total_output_tokens": total_out,
        "total_raw_tokens": total_raw,
        "total_error_tokens": total_err,
        "final_code_tokens": final_toks,
        "binary_bytes": binary_bytes,
        "attempts": attempts,
    }
    print(
        f"[{task.name:8s} | {lang:2s}] passed={str(passed):5s} iters={len(attempts)} "
        f"final_o200k={final_toks['o200k']:4d} total_out_o200k={total_out['o200k']:4d} "
        f"err_o200k={total_err['o200k']:4d} bin={binary_bytes}",
        flush=True,
    )
    return res


def main() -> int:
    ap = argparse.ArgumentParser(description="Real LLM evaluation: ark vs C vs Rust")
    ap.add_argument("--model", default=MODEL, help=f"LLM model name (default {MODEL})")
    ap.add_argument("--workers", type=int, default=3, help="Parallel ThreadPoolExecutor workers (default 3)")
    ap.add_argument("--tasks", nargs="*", default=[t.name for t in TASKS])
    ap.add_argument("--langs", nargs="*", default=["c", "rs", "ak"], help="Languages (space or comma separated: c,rs,ak)")
    ap.add_argument("--out-dir", default=str(RESULTS_DIR), help="Output directory for results.json and generated code")
    args = ap.parse_args()

    langs = [x.strip() for item in args.langs for x in item.split(",") if x.strip()]
    tasks = [x.strip() for item in args.tasks for x in item.split(",") if x.strip()]
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    spec_text = SPEC_PATH.read_text(encoding="utf-8")
    spec_toks = count_tokens(spec_text)

    task_map = {t.name: t for t in TASKS}
    pairs = [(task_map[tn], ln) for tn in tasks for ln in langs]

    print(
        f"Starting LLM eval: {len(pairs)} runs, model={args.model}, langs={langs}, max_iters={MAX_ITERS}, "
        f"workers={args.workers}, out_dir={out_dir}, spec_tokens={spec_toks}",
        flush=True,
    )
    t_start = time.monotonic()
    results: list[dict] = []

    with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as ex:
        futs = {ex.submit(evaluate_pair, t, ln, spec_text, args.model): (t.name, ln) for t, ln in pairs}
        for fut in concurrent.futures.as_completed(futs):
            tn, ln = futs[fut]
            try:
                res = fut.result()
                results.append(res)
                # Save final generated code immediately
                ext = LANG_INFO[ln]["ext"]
                if res["attempts"]:
                    (out_dir / f"{tn}_{ln}.{ext}").write_text(
                        res["attempts"][-1]["code"], encoding="utf-8"
                    )
            except Exception as e:
                print(f"[{tn:8s} | {ln:2s}] FATAL: {e}", file=sys.stderr, flush=True)
                raise

    # Deterministic ordering: task order, then c / rs / ak
    t_order = {t.name: i for i, t in enumerate(TASKS)}
    l_order = {"c": 0, "rs": 1, "ak": 2}
    results.sort(key=lambda r: (t_order.get(r["task"], 99), l_order.get(r["lang"], 99)))

    elapsed = round(time.monotonic() - t_start, 2)
    payload = {
        "meta": {
            "model": args.model,
            "max_iters": MAX_ITERS,
            "elapsed_sec": elapsed,
            "spec_path": str(SPEC_PATH.relative_to(ROOT)),
            "spec_tokens": spec_toks,
            "tasks": tasks,
            "langs": langs,
        },
        "results": results,
    }
    out_json = out_dir / "results.json"
    out_json.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"Done in {elapsed}s. Saved {out_json}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
