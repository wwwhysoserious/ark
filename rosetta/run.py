#!/usr/bin/env python3
"""Automated Rosetta test runner and benchmark suite for ark vs C99 vs Rust.

Usage:
  .venv/bin/python rosetta/run.py [--case NAME] [--langs ak,c,rs] [--report] [--check-tree-shake]
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import tiktoken

ROOT = Path(__file__).resolve().parent.parent
ROSETTA_DIR = ROOT / "rosetta"
ARK_BIN = str(ROOT / "compiler" / "ark")
ENCS = {
    "o200k": tiktoken.get_encoding("o200k_base"),
    "cl100k": tiktoken.get_encoding("cl100k_base"),
}
TIMEOUT_RUN = 10.0
TIMEOUT_COMPILE = 60.0


def find_rustc() -> str:
    candidates = [
        shutil.which("rustc") or "",
        os.path.expanduser("~/.cache/rust/bin/rustc"),
    ]
    for c in candidates:
        if c and Path(c).is_file():
            return c
    raise RuntimeError("rustc not found")


def find_gcc() -> str:
    p = shutil.which("gcc")
    if not p:
        raise RuntimeError("gcc not found")
    return p


def count_tokens_for_files(files: list[Path]) -> dict:
    total_o200k = 0
    total_cl100k = 0
    total_bytes = 0
    total_lines = 0
    rel_files = []
    for f in files:
        txt = f.read_text(encoding="utf-8")
        total_o200k += len(ENCS["o200k"].encode(txt, disallowed_special=()))
        total_cl100k += len(ENCS["cl100k"].encode(txt, disallowed_special=()))
        total_bytes += len(txt.encode("utf-8"))
        total_lines += len(txt.splitlines())
        rel_files.append(f.name)
    return {
        "o200k": total_o200k,
        "cl100k": total_cl100k,
        "bytes": total_bytes,
        "lines": total_lines,
        "file_count": len(files),
    }


def lang_source_files(case_dir: Path, lang: str) -> list[Path]:
    if lang == "ak":
        return sorted(case_dir.rglob("*.ak"))
    if lang == "c":
        return sorted(list(case_dir.rglob("*.c")) + list(case_dir.rglob("*.h")))
    if lang == "rs":
        return sorted(case_dir.rglob("*.rs"))
    raise ValueError(f"unknown lang: {lang}")


def discover_cases(case_filter: str | None) -> list[Path]:
    dirs = sorted(
        d for d in ROSETTA_DIR.iterdir()
        if d.is_dir() and (d / "case.json").is_file()
    )
    if case_filter:
        exact = [d for d in dirs if d.name == case_filter]
        if exact:
            return exact
        matched = [d for d in dirs if case_filter in d.name]
        if not matched:
            raise SystemExit(f"No case matching '{case_filter}'")
        return matched
    return dirs


def run_binary(bin_path: Path, args: list[str], stdin_bytes: bytes | None, expected_exit: int, expected_out: bytes) -> dict:
    t0 = time.perf_counter()
    try:
        r = subprocess.run(
            [str(bin_path), *args],
            input=stdin_bytes,
            capture_output=True,
            timeout=TIMEOUT_RUN,
        )
    except subprocess.TimeoutExpired:
        return {"ok": False, "error": f"timeout after {TIMEOUT_RUN}s", "run_ms": TIMEOUT_RUN * 1000.0}
    run_ms = (time.perf_counter() - t0) * 1000.0
    if r.returncode != expected_exit:
        err_txt = r.stderr.decode("utf-8", errors="replace").strip()
        return {
            "ok": False,
            "error": f"exit {r.returncode} != {expected_exit}" + (f" ({err_txt[:160]})" if err_txt else ""),
            "run_ms": round(run_ms, 3),
        }
    if r.stdout != expected_out:
        got_preview = r.stdout.decode("utf-8", errors="replace")[:200]
        exp_preview = expected_out.decode("utf-8", errors="replace")[:200]
        return {
            "ok": False,
            "error": f"stdout mismatch\n  expected: {exp_preview!r}\n  got:      {got_preview!r}",
            "run_ms": round(run_ms, 3),
        }
    return {"ok": True, "error": None, "run_ms": round(run_ms, 3)}


def check_tree_shake(case_dir: Path, meta: dict) -> dict:
    absent = meta.get("tree_shake_absent") or []
    if not absent:
        return {"checked": False, "ok": True, "missing_absent": [], "leaked": []}
    cmd = [ARK_BIN, "emit-c", str(case_dir / "main.ak")]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=TIMEOUT_COMPILE)
    if r.returncode != 0:
        return {"checked": True, "ok": False, "error": f"emit-c failed: {r.stderr.strip()}", "leaked": []}
    c_src = r.stdout
    leaked = [sym for sym in absent if sym in c_src]
    return {
        "checked": True,
        "ok": len(leaked) == 0,
        "leaked": leaked,
        "verified_absent": [sym for sym in absent if sym not in c_src],
        "error": f"unused symbols leaked into C99: {', '.join(leaked)}" if leaked else None,
    }


def eval_case(case_dir: Path, langs: list[str], gcc: str, rustc: str, do_tree_shake: bool) -> dict:
    meta = json.loads((case_dir / "case.json").read_text(encoding="utf-8"))
    expected_out = (case_dir / "expected.out").read_bytes()
    expected_exit = int(meta.get("expected_exit", 0))
    stdin_bytes = None
    if meta.get("stdin"):
        stdin_path = case_dir / meta["stdin"]
        stdin_bytes = stdin_path.read_bytes()

    case_res = {
        "name": meta["name"],
        "dir": case_dir.name,
        "category": meta.get("category", ""),
        "description": meta.get("description", ""),
        "features": meta.get("features", []),
        "langs": {},
        "tree_shake": None,
        "ok": True,
    }

    with tempfile.TemporaryDirectory(prefix=f"rosetta_{case_dir.name}_") as td_s:
        td = Path(td_s)
        resolved_args = [
            a.replace("{case_dir}", str(case_dir)).replace("{tmp}", str(td))
            for a in meta.get("args", [])
        ]

        for lang in langs:
            src_files = lang_source_files(case_dir, lang)
            toks = count_tokens_for_files(src_files)
            entry = {
                "ok": False,
                "tokens": toks,
                "bin_bytes": None,
                "small_bin_bytes": None,
                "compile_ms": None,
                "run_ms": None,
                "error": None,
            }
            bin_path = td / f"prog_{lang}"
            t0 = time.perf_counter()
            if lang == "ak":
                cmd = [ARK_BIN, "build", "--werror", str(case_dir / "main.ak"), "-o", str(bin_path)]
                r = subprocess.run(cmd, capture_output=True, text=True, timeout=TIMEOUT_COMPILE)
                compile_ms = (time.perf_counter() - t0) * 1000.0
                entry["compile_ms"] = round(compile_ms, 2)
                if r.returncode != 0 or r.stderr.strip():
                    entry["error"] = f"compile failed: {(r.stderr or r.stdout).strip()}"
                else:
                    entry["bin_bytes"] = bin_path.stat().st_size
                    # Also build --small to record minimum binary size
                    small_path = td / "prog_ak_small"
                    rs = subprocess.run(
                        [ARK_BIN, "build", "--werror", "--small", str(case_dir / "main.ak"), "-o", str(small_path)],
                        capture_output=True, text=True, timeout=TIMEOUT_COMPILE,
                    )
                    if rs.returncode != 0 or rs.stderr.strip():
                        entry["error"] = f"--small compile failed: {(rs.stderr or rs.stdout).strip()}"
                    else:
                        entry["small_bin_bytes"] = small_path.stat().st_size
                        run_r = run_binary(bin_path, resolved_args, stdin_bytes, expected_exit, expected_out)
                        entry["run_ms"] = run_r["run_ms"]
                        entry["ok"] = run_r["ok"]
                        entry["error"] = run_r["error"]
            elif lang == "c":
                cmd = [
                    gcc, "-O3", "-std=c99", "-D_POSIX_C_SOURCE=200809L",
                    "-Wall", "-Wextra", "-Werror",
                    str(case_dir / "main.c"), "-o", str(bin_path),
                ]
                for lib in meta.get("c_libs", []):
                    cmd.append(f"-l{lib}")
                r = subprocess.run(cmd, capture_output=True, text=True, timeout=TIMEOUT_COMPILE)
                compile_ms = (time.perf_counter() - t0) * 1000.0
                entry["compile_ms"] = round(compile_ms, 2)
                if r.returncode != 0 or r.stderr.strip():
                    entry["error"] = f"compile failed: {(r.stderr or r.stdout).strip()}"
                else:
                    entry["bin_bytes"] = bin_path.stat().st_size
                    run_r = run_binary(bin_path, resolved_args, stdin_bytes, expected_exit, expected_out)
                    entry["run_ms"] = run_r["run_ms"]
                    entry["ok"] = run_r["ok"]
                    entry["error"] = run_r["error"]
            elif lang == "rs":
                cmd = [
                    rustc, "-O", "--edition", "2021", "-D", "warnings",
                    str(case_dir / "main.rs"), "-o", str(bin_path),
                ]
                r = subprocess.run(cmd, capture_output=True, text=True, timeout=TIMEOUT_COMPILE)
                compile_ms = (time.perf_counter() - t0) * 1000.0
                entry["compile_ms"] = round(compile_ms, 2)
                if r.returncode != 0 or r.stderr.strip():
                    entry["error"] = f"compile failed: {(r.stderr or r.stdout).strip()}"
                else:
                    entry["bin_bytes"] = bin_path.stat().st_size
                    run_r = run_binary(bin_path, resolved_args, stdin_bytes, expected_exit, expected_out)
                    entry["run_ms"] = run_r["run_ms"]
                    entry["ok"] = run_r["ok"]
                    entry["error"] = run_r["error"]
            else:
                raise ValueError(f"unsupported lang {lang}")

            case_res["langs"][lang] = entry
            if not entry["ok"]:
                case_res["ok"] = False

    if do_tree_shake and "ak" in langs:
        ts = check_tree_shake(case_dir, meta)
        case_res["tree_shake"] = ts
        if not ts["ok"]:
            case_res["ok"] = False

    return case_res


def pct_saved(ak: int, other: int) -> float:
    return (1.0 - ak / other) * 100.0 if other else 0.0


def fmt_kb(b: int | None) -> str:
    if b is None:
        return "-"
    if b >= 1_000_000:
        return f"{b / (1024 * 1024):.2f} MB"
    return f"{b / 1024:.1f} KB"


def compute_summary(results: list[dict], langs: list[str]) -> dict:
    summary = {
        "total_cases": len(results),
        "passed_cases": sum(1 for r in results if r["ok"]),
        "langs": {},
        "comparisons": {},
    }
    for lang in langs:
        ok_cnt = sum(1 for r in results if r["langs"][lang]["ok"])
        o200k = [r["langs"][lang]["tokens"]["o200k"] for r in results]
        cl100k = [r["langs"][lang]["tokens"]["cl100k"] for r in results]
        bins = [r["langs"][lang]["bin_bytes"] for r in results if r["langs"][lang]["bin_bytes"] is not None]
        smalls = [r["langs"][lang]["small_bin_bytes"] for r in results if r["langs"][lang]["small_bin_bytes"] is not None]
        cmps = [r["langs"][lang]["compile_ms"] for r in results if r["langs"][lang]["compile_ms"] is not None]
        runs = [r["langs"][lang]["run_ms"] for r in results if r["langs"][lang]["run_ms"] is not None]
        summary["langs"][lang] = {
            "passed": ok_cnt,
            "total_o200k": sum(o200k),
            "avg_o200k": round(sum(o200k) / len(o200k), 2) if o200k else 0.0,
            "total_cl100k": sum(cl100k),
            "avg_cl100k": round(sum(cl100k) / len(cl100k), 2) if cl100k else 0.0,
            "avg_bin_bytes": round(sum(bins) / len(bins), 1) if bins else None,
            "avg_small_bin_bytes": round(sum(smalls) / len(smalls), 1) if smalls else None,
            "avg_compile_ms": round(sum(cmps) / len(cmps), 2) if cmps else None,
            "avg_run_ms": round(sum(runs) / len(runs), 3) if runs else None,
        }

    if "ak" in langs:
        for base in ("c", "rs"):
            if base not in langs:
                continue
            per_case_o = []
            per_case_c = []
            for r in results:
                ak_o = r["langs"]["ak"]["tokens"]["o200k"]
                bs_o = r["langs"][base]["tokens"]["o200k"]
                ak_c = r["langs"]["ak"]["tokens"]["cl100k"]
                bs_c = r["langs"][base]["tokens"]["cl100k"]
                per_case_o.append((pct_saved(ak_o, bs_o), r["name"], ak_o, bs_o))
                per_case_c.append((pct_saved(ak_c, bs_c), r["name"], ak_c, bs_c))
            tot_o = pct_saved(summary["langs"]["ak"]["total_o200k"], summary["langs"][base]["total_o200k"])
            tot_c = pct_saved(summary["langs"]["ak"]["total_cl100k"], summary["langs"][base]["total_cl100k"])
            best_o = max(per_case_o, key=lambda x: x[0])
            worst_o = min(per_case_o, key=lambda x: x[0])
            best_c = max(per_case_c, key=lambda x: x[0])
            worst_c = min(per_case_c, key=lambda x: x[0])
            summary["comparisons"][f"ak_vs_{base}"] = {
                "total_saved_o200k_pct": round(tot_o, 2),
                "total_saved_cl100k_pct": round(tot_c, 2),
                "best_o200k": {"case": best_o[1], "saved_pct": round(best_o[0], 2), "ak": best_o[2], base: best_o[3]},
                "worst_o200k": {"case": worst_o[1], "saved_pct": round(worst_o[0], 2), "ak": worst_o[2], base: worst_o[3]},
                "best_cl100k": {"case": best_c[1], "saved_pct": round(best_c[0], 2), "ak": best_c[2], base: best_c[3]},
                "worst_cl100k": {"case": worst_c[1], "saved_pct": round(worst_c[0], 2), "ak": worst_c[2], base: worst_c[3]},
            }
    return summary


def write_reports(results: list[dict], summary: dict, langs: list[str], checked_ts: bool):
    payload = {"summary": summary, "cases": results}
    (ROSETTA_DIR / "results.json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    lines = [
        "# Rosetta Suite Results (`ark` v0.2 vs C99 vs Rust)",
        "",
        f"Generated by `rosetta/run.py`. Cases passed: **{summary['passed_cases']}/{summary['total_cases']}**.",
        "",
        "## Aggregate Summary",
        "",
        "| Language | Passed | Total `o200k` | Avg `o200k` | Total `cl100k` | Avg `cl100k` | Avg Binary (`-O3`) | Avg `--small` | Avg Compile | Avg Run |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    labels = {"ak": "`ark`", "c": "C99 (`gcc -O3`)", "rs": "Rust (`rustc -O`)"}
    for l in langs:
        s = summary["langs"][l]
        lines.append(
            f"| {labels[l]} | {s['passed']}/{summary['total_cases']} | {s['total_o200k']} | {s['avg_o200k']:.1f} | "
            f"{s['total_cl100k']} | {s['avg_cl100k']:.1f} | {fmt_kb(s['avg_bin_bytes'])} | "
            f"{fmt_kb(s['avg_small_bin_bytes'])} | {s['avg_compile_ms']:.1f} ms | {s['avg_run_ms']:.2f} ms |"
        )

    if summary["comparisons"]:
        lines += ["", "## Token Savings (`ark` vs Baselines)", ""]
        for key, label in (("ak_vs_c", "vs C99"), ("ak_vs_rs", "vs Rust")):
            if key not in summary["comparisons"]:
                continue
            cmp = summary["comparisons"][key]
            bo, wo = cmp["best_o200k"], cmp["worst_o200k"]
            lines.append(
                f"- **`ark` {label}**: **{cmp['total_saved_o200k_pct']:+.1f}%** (`o200k_base`) / "
                f"**{cmp['total_saved_cl100k_pct']:+.1f}%** (`cl100k_base`) — "
                f"best: `{bo['case']}` ({bo['saved_pct']:+.1f}%), "
                f"worst: `{wo['case']}` ({wo['saved_pct']:+.1f}%)"
            )

    lines += [
        "",
        "## Per-Case Breakdown",
        "",
        "| Case | Category | Status | `ark` tok (`o200k`/`cl100k`) | C99 tok | Rust tok | vs C99 (`o200k`) | vs Rust (`o200k`) | `ark` bin (`-O3`/`--small`) | C99 bin | Rust bin |",
        "|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for r in results:
        st = "PASS" if r["ok"] else "FAIL"
        ak = r["langs"].get("ak")
        cc = r["langs"].get("c")
        rs = r["langs"].get("rs")
        ak_t = f"{ak['tokens']['o200k']}/{ak['tokens']['cl100k']}" if ak else "-"
        c_t = f"{cc['tokens']['o200k']}/{cc['tokens']['cl100k']}" if cc else "-"
        rs_t = f"{rs['tokens']['o200k']}/{rs['tokens']['cl100k']}" if rs else "-"
        vs_c = f"{pct_saved(ak['tokens']['o200k'], cc['tokens']['o200k']):+.1f}%" if (ak and cc) else "-"
        vs_r = f"{pct_saved(ak['tokens']['o200k'], rs['tokens']['o200k']):+.1f}%" if (ak and rs) else "-"
        ak_b = f"{fmt_kb(ak['bin_bytes'])} / {fmt_kb(ak['small_bin_bytes'])}" if ak else "-"
        c_b = fmt_kb(cc["bin_bytes"]) if cc else "-"
        rs_b = fmt_kb(rs["bin_bytes"]) if rs else "-"
        lines.append(
            f"| `{r['name']}` | {r['category']} | {st} | {ak_t} | {c_t} | {rs_t} | {vs_c} | {vs_r} | {ak_b} | {c_b} | {rs_b} |"
        )

    if checked_ts:
        lines += ["", "## Tree-Shaking Verification (`ark emit-c`)", ""]
        for r in results:
            ts = r.get("tree_shake")
            if ts and ts.get("checked"):
                status = "PASS" if ts["ok"] else "FAIL"
                absent = ", ".join(f"`{s}`" for s in ts.get("verified_absent", []))
                lines.append(f"- `{r['name']}`: **{status}** — confirmed absent from C99: {absent}")

    (ROSETTA_DIR / "RESULTS.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser(description="Run the ark Rosetta 20-case reference suite")
    ap.add_argument("--case", default=None, help="Run a single case by name or substring")
    ap.add_argument("--langs", default="ak,c,rs", help="Comma-separated languages to test (default: ak,c,rs)")
    ap.add_argument("--report", action="store_true", help="Write rosetta/RESULTS.md and rosetta/results.json")
    ap.add_argument("--check-tree-shake", action="store_true", help="Verify unused module symbols are absent in `ark emit-c`")
    args = ap.parse_args()

    langs = [x.strip() for x in args.langs.split(",") if x.strip()]
    for l in langs:
        if l not in ("ak", "c", "rs"):
            raise SystemExit(f"Unsupported language: {l}")

    gcc = find_gcc() if "c" in langs else ""
    rustc = find_rustc() if "rs" in langs else ""
    cases = discover_cases(args.case)

    results = []
    all_ok = True
    for case_dir in cases:
        res = eval_case(case_dir, langs, gcc, rustc, args.check_tree_shake)
        results.append(res)
        if not res["ok"]:
            all_ok = False
        parts = []
        for l in langs:
            lr = res["langs"][l]
            tag = "OK" if lr["ok"] else "FAIL"
            parts.append(f"{l}:{tag}({lr['tokens']['o200k']}t)")
        ts_str = ""
        if res["tree_shake"] and res["tree_shake"]["checked"]:
            ts_str = " ts:" + ("OK" if res["tree_shake"]["ok"] else "FAIL")
        print(f"[{'PASS' if res['ok'] else 'FAIL'}] {res['name']:20s}  " + "  ".join(parts) + ts_str)
        if not res["ok"]:
            for l in langs:
                if res["langs"][l]["error"]:
                    print(f"       {l} error: {res['langs'][l]['error']}")
            if res["tree_shake"] and res["tree_shake"].get("error"):
                print(f"       tree-shake error: {res['tree_shake']['error']}")

    summary = compute_summary(results, langs)
    print()
    print(f"Summary: {summary['passed_cases']}/{summary['total_cases']} cases passed")
    for l in langs:
        s = summary["langs"][l]
        extra = f", small={fmt_kb(s['avg_small_bin_bytes'])}" if s["avg_small_bin_bytes"] else ""
        print(
            f"  {l:2s}: {s['passed']}/{summary['total_cases']} OK | "
            f"o200k={s['total_o200k']} (avg {s['avg_o200k']:.1f}) | "
            f"cl100k={s['total_cl100k']} (avg {s['avg_cl100k']:.1f}) | "
            f"bin={fmt_kb(s['avg_bin_bytes'])}{extra}"
        )
    for key, label in (("ak_vs_c", "ark vs C99 "), ("ak_vs_rs", "ark vs Rust")):
        if key in summary["comparisons"]:
            c = summary["comparisons"][key]
            print(
                f"  {label}: {c['total_saved_o200k_pct']:+.1f}% o200k / {c['total_saved_cl100k_pct']:+.1f}% cl100k "
                f"(best: {c['best_o200k']['case']} {c['best_o200k']['saved_pct']:+.1f}%, "
                f"worst: {c['worst_o200k']['case']} {c['worst_o200k']['saved_pct']:+.1f}%)"
            )

    if args.report:
        write_reports(results, summary, langs, args.check_tree_shake)
        print(f"Reports written to {ROSETTA_DIR / 'RESULTS.md'} and {ROSETTA_DIR / 'results.json'}")

    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
