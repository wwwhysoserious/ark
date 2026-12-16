#!/usr/bin/env python3
"""Independent mechanical validator for the ark v0.2 JSONL dataset.

Exit code 0 ONLY if 100% of checks pass:
  1. Valid JSONL, complete schema, unique IDs, exact token counts.
  2. Disjoint train/eval splits with zero source_case leakage whose union == ark_all.jsonl.
  3. AGENT_SPEC.md (and spec/LLM_GUIDE.md) strictly < 1500 tokens in o200k_base and cl100k_base,
     and its embedded example compiles cleanly with `compiler/ark build --werror`.
  4. EVERY record's assistant ark code (single-file or multi-file) compiles cleanly with
     `compiler/ark build --werror`.
  5. EVERY error_repair record's broken ark code fails `compiler/ark check` with the
     EXACT 1-line diagnostic embedded in the user prompt.
  6. Required error families (S1-S4, E1-E16, B1, M1, U1-U3) are covered.
"""
from __future__ import annotations

import concurrent.futures
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import tiktoken

ROOT = Path(__file__).resolve().parent.parent
DATASET_DIR = ROOT / "dataset"
SPEC_PATH = ROOT / "AGENT_SPEC.md"
GUIDE_PATH = ROOT / "spec" / "LLM_GUIDE.md"
ARK_BIN = str(ROOT / "compiler" / "ark")

ENC_O200K = tiktoken.get_encoding("o200k_base")
ENC_CL100K = tiktoken.get_encoding("cl100k_base")

VALID_KINDS = {"task_to_ark", "c_to_ark", "rust_to_ark", "error_repair"}
REQUIRED_ERROR_CODES = {
    "S1", "S2", "S3", "S4",
    "E1", "E2", "E3", "E4", "E5", "E6", "E7", "E8",
    "E9", "E10", "E11", "E12", "E13", "E14", "E15", "E16",
    "B1", "M1", "U1", "U2", "U3",
}

MULTI_FILE_RE = re.compile(r"File:\s*`([^`]+)`\s*\r?\n```ark[ \t]*\r?\n(.*?)```", re.S)
SINGLE_ARK_RE = re.compile(r"```ark[ \t]*\r?\n(.*?)```", re.S)
DIAG_BLOCK_RE = re.compile(
    r"Compiler diagnostic \(`ark check`\):\s*\r?\n```[ \t]*\r?\n(.*?)```", re.S
)


def count_tokens(text: str) -> tuple[int, int]:
    return (
        len(ENC_O200K.encode(text, disallowed_special=())),
        len(ENC_CL100K.encode(text, disallowed_special=())),
    )


def extract_ark_files(text: str) -> list[tuple[str, str]]:
    """Extract multi-file or single-file ark code blocks from markdown text."""
    multi = MULTI_FILE_RE.findall(text)
    if multi:
        return [(rel.strip(), code.rstrip() + "\n") for rel, code in multi]
    singles = SINGLE_ARK_RE.findall(text)
    if len(singles) == 1:
        return [("main.ak", singles[0].rstrip() + "\n")]
    if len(singles) > 1:
        raise ValueError(f"Found {len(singles)} unlabeled ark blocks without File: headers")
    raise ValueError("No ark fenced code block found")


def load_jsonl(path: Path) -> list[dict]:
    if not path.is_file():
        raise FileNotFoundError(f"Missing dataset file: {path}")
    rows = []
    for idx, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            raise ValueError(f"{path.name}:{idx}: empty line in JSONL")
        try:
            obj = json.loads(line)
        except json.JSONDecodeError as e:
            raise ValueError(f"{path.name}:{idx}: invalid JSON: {e}") from e
        rows.append(obj)
    return rows


def check_spec() -> tuple[dict, list[str]]:
    errors: list[str] = []
    info: dict = {}
    for label, path in (("AGENT_SPEC.md", SPEC_PATH), ("spec/LLM_GUIDE.md", GUIDE_PATH)):
        if not path.is_file():
            errors.append(f"Missing {label}")
            continue
        txt = path.read_text(encoding="utf-8")
        o200k, cl100k = count_tokens(txt)
        info[label] = {"o200k": o200k, "cl100k": cl100k}
        if o200k >= 1500:
            errors.append(f"{label}: o200k_base={o200k} >= 1500")
        if cl100k >= 1500:
            errors.append(f"{label}: cl100k_base={cl100k} >= 1500")

    # Compile embedded example in AGENT_SPEC.md
    if SPEC_PATH.is_file():
        try:
            files = extract_ark_files(SPEC_PATH.read_text(encoding="utf-8"))
            ok, msg = run_ark_build(files)
            if not ok:
                errors.append(f"AGENT_SPEC.md embedded example failed ark build --werror: {msg}")
        except Exception as e:
            errors.append(f"AGENT_SPEC.md example extraction failed: {e}")
    return info, errors


def run_ark_build(files: list[tuple[str, str]]) -> tuple[bool, str]:
    with tempfile.TemporaryDirectory(prefix="ark_val_build_") as td_s:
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
        out = td / "bin"
        r = subprocess.run(
            [ARK_BIN, "build", "--werror", str(entry), "-o", str(out)],
            capture_output=True,
            text=True,
            timeout=60,
        )
        if r.returncode != 0 or r.stderr.strip():
            return False, (r.stderr or r.stdout or f"rc={r.returncode}").strip()
    return True, ""


def run_ark_check(files: list[tuple[str, str]]) -> tuple[int, str]:
    with tempfile.TemporaryDirectory(prefix="ark_val_check_") as td_s:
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
        return r.returncode, r.stderr.strip()


def validate_record(rec: dict) -> tuple[str, list[str], str | None]:
    errs: list[str] = []
    rec_id = str(rec.get("id", "<missing-id>"))

    # Schema checks
    for key in ("id", "kind", "source_case", "messages", "meta"):
        if key not in rec:
            errs.append(f"{rec_id}: missing top-level key '{key}'")
    if errs:
        return rec_id, errs, None

    if rec["kind"] not in VALID_KINDS:
        errs.append(f"{rec_id}: invalid kind '{rec['kind']}'")

    msgs = rec["messages"]
    if not isinstance(msgs, list) or len(msgs) != 3:
        errs.append(f"{rec_id}: expected 3 messages (system, user, assistant)")
        return rec_id, errs, None
    roles = [m.get("role") for m in msgs]
    if roles != ["system", "user", "assistant"]:
        errs.append(f"{rec_id}: unexpected roles {roles}")
    for m in msgs:
        if not isinstance(m.get("content"), str) or not m["content"].strip():
            errs.append(f"{rec_id}: empty content for role {m.get('role')}")

    meta = rec["meta"]
    for mk in ("tokens_o200k", "tokens_cl100k", "multi_file", "verified"):
        if mk not in meta:
            errs.append(f"{rec_id}: missing meta.{mk}")
    if meta.get("verified") is not True:
        errs.append(f"{rec_id}: meta.verified is not True")

    # Verify exact token counts
    calc_o, calc_c = 0, 0
    for m in msgs:
        o, c = count_tokens(m["content"])
        calc_o += o
        calc_c += c
    if meta.get("tokens_o200k") != calc_o or meta.get("tokens_cl100k") != calc_c:
        errs.append(
            f"{rec_id}: token mismatch meta=({meta.get('tokens_o200k')},{meta.get('tokens_cl100k')}) "
            f"actual=({calc_o},{calc_c})"
        )

    # Extract and compile assistant code with `ark build --werror`
    try:
        asst_files = extract_ark_files(msgs[2]["content"])
    except Exception as e:
        errs.append(f"{rec_id}: failed to extract assistant ark code: {e}")
        return rec_id, errs, None

    if bool(meta.get("multi_file")) != (len(asst_files) > 1):
        errs.append(
            f"{rec_id}: meta.multi_file={meta.get('multi_file')} does not match extracted file count {len(asst_files)}"
        )

    ok_build, build_err = run_ark_build(asst_files)
    if not ok_build:
        errs.append(f"{rec_id}: assistant code failed `ark build --werror`: {build_err}")

    # For error_repair: extract broken code + diagnostic from user prompt and verify `ark check`
    diag_code = None
    if rec["kind"] == "error_repair":
        user_txt = msgs[1]["content"]
        m_diag = DIAG_BLOCK_RE.search(user_txt)
        if not m_diag:
            errs.append(f"{rec_id}: missing diagnostic block in user prompt")
        else:
            expected_diag = m_diag.group(1).strip()
            diag_code = expected_diag.split("@", 1)[0] if "@" in expected_diag else None
            try:
                broken_files = extract_ark_files(user_txt)
            except Exception as e:
                errs.append(f"{rec_id}: failed to extract broken ark code: {e}")
            else:
                rc, actual_diag = run_ark_check(broken_files)
                if rc == 0:
                    errs.append(f"{rec_id}: broken code unexpectedly passed `ark check`")
                elif actual_diag != expected_diag:
                    errs.append(
                        f"{rec_id}: diagnostic mismatch\n  prompt: {expected_diag!r}\n  actual: {actual_diag!r}"
                    )

    return rec_id, errs, diag_code


def main() -> int:
    errors: list[str] = []

    # 1. Check AGENT_SPEC.md budget and example
    spec_info, spec_errs = check_spec()
    errors.extend(spec_errs)

    # 2. Load JSONL files
    all_rows = load_jsonl(DATASET_DIR / "ark_all.jsonl")
    train_rows = load_jsonl(DATASET_DIR / "ark_train.jsonl")
    eval_rows = load_jsonl(DATASET_DIR / "ark_eval.jsonl")

    # 3. Check unique IDs and split integrity
    all_ids = [r.get("id") for r in all_rows]
    if len(all_ids) != len(set(all_ids)):
        errors.append("Duplicate IDs found in ark_all.jsonl")

    train_ids = {r["id"] for r in train_rows}
    eval_ids = {r["id"] for r in eval_rows}
    if train_ids & eval_ids:
        errors.append(f"Train/eval ID overlap: {sorted(train_ids & eval_ids)}")
    if (train_ids | eval_ids) != set(all_ids):
        errors.append("Union of train and eval IDs does not equal ark_all.jsonl")

    by_id_all = {r["id"]: r for r in all_rows}
    for split_name, rows in (("train", train_rows), ("eval", eval_rows)):
        for r in rows:
            if by_id_all.get(r["id"]) != r:
                errors.append(f"{split_name} record {r['id']} differs from ark_all.jsonl")

    train_cases = {r["source_case"] for r in train_rows}
    eval_cases = {r["source_case"] for r in eval_rows}
    leak = train_cases & eval_cases
    if leak:
        errors.append(f"source_case leakage between train and eval: {sorted(leak)}")

    # 4. Mechanically validate every single record in parallel
    workers = min(8, max(2, os.cpu_count() or 4))
    compiled_ok = 0
    error_repair_ok = 0
    error_repair_total = sum(1 for r in all_rows if r.get("kind") == "error_repair")
    seen_error_codes: set[str] = set()

    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
        futs = [ex.submit(validate_record, rec) for rec in all_rows]
        for fut in concurrent.futures.as_completed(futs):
            rec_id, rec_errs, diag_code = fut.result()
            if rec_errs:
                errors.extend(rec_errs)
            else:
                compiled_ok += 1
                if diag_code:
                    seen_error_codes.add(diag_code)
                    error_repair_ok += 1

    missing_codes = sorted(REQUIRED_ERROR_CODES - seen_error_codes)
    if missing_codes:
        errors.append(f"Missing required error codes in error_repair: {missing_codes}")

    # 5. Compute and print statistics
    by_kind: dict[str, dict[str, int]] = {}
    for k in sorted(VALID_KINDS):
        by_kind[k] = {"all": 0, "train": 0, "eval": 0, "o200k": 0, "cl100k": 0, "asst_o200k": 0, "asst_cl100k": 0}
    for r in all_rows:
        k = r["kind"]
        by_kind[k]["all"] += 1
        by_kind[k]["o200k"] += r["meta"]["tokens_o200k"]
        by_kind[k]["cl100k"] += r["meta"]["tokens_cl100k"]
        by_kind[k]["asst_o200k"] += r["meta"].get("assistant_tokens_o200k", 0)
        by_kind[k]["asst_cl100k"] += r["meta"].get("assistant_tokens_cl100k", 0)
    for r in train_rows:
        by_kind[r["kind"]]["train"] += 1
    for r in eval_rows:
        by_kind[r["kind"]]["eval"] += 1

    tot_o = sum(r["meta"]["tokens_o200k"] for r in all_rows)
    tot_c = sum(r["meta"]["tokens_cl100k"] for r in all_rows)
    tot_ao = sum(r["meta"].get("assistant_tokens_o200k", 0) for r in all_rows)
    tot_ac = sum(r["meta"].get("assistant_tokens_cl100k", 0) for r in all_rows)
    n = len(all_rows)

    print("=== AGENT_SPEC.md Budget ===")
    for label, d in spec_info.items():
        print(f"  {label:18s}: o200k={d['o200k']} (<1500), cl100k={d['cl100k']} (<1500)")

    print("\n=== Dataset Summary ===")
    print(f"  Total records    : {n} (train={len(train_rows)} [{len(train_rows)/n*100:.1f}%], eval={len(eval_rows)} [{len(eval_rows)/n*100:.1f}%])")
    print(f"  Source-case leak : {len(leak)} (disjoint={len(leak)==0})")
    print(f"  Multi-file recs  : {sum(1 for r in all_rows if r['meta']['multi_file'])}")
    print(f"  Total tokens     : o200k={tot_o} (avg {tot_o/n:.1f}), cl100k={tot_c} (avg {tot_c/n:.1f})")
    print(f"  Assistant tokens : o200k={tot_ao} (avg {tot_ao/n:.1f}), cl100k={tot_ac} (avg {tot_ac/n:.1f})")
    print("\n  Per-kind breakdown:")
    for k, st in by_kind.items():
        avg_o = st["o200k"] / st["all"] if st["all"] else 0.0
        avg_c = st["cl100k"] / st["all"] if st["all"] else 0.0
        avg_ao = st["asst_o200k"] / st["all"] if st["all"] else 0.0
        print(
            f"    {k:13s}: total={st['all']:2d} (train={st['train']:2d}, eval={st['eval']:2d}) | "
            f"avg_tok={avg_o:6.1f}/{avg_c:6.1f} | avg_asst_o200k={avg_ao:5.1f}"
        )

    print("\n=== Mechanical Verification ===")
    print(f"  Compiled (`ark build --werror`): {compiled_ok}/{n} ({compiled_ok/n*100:.1f}%)")
    print(f"  Error diagnostics (`ark check`): {error_repair_ok}/{error_repair_total} ({error_repair_ok/error_repair_total*100:.1f}%)")
    print(f"  Error codes covered ({len(seen_error_codes)}): {', '.join(sorted(seen_error_codes))}")

    if errors:
        print(f"\nVALIDATION FAILED ({len(errors)} errors):", file=sys.stderr)
        for e in errors:
            print(f"  - {e}", file=sys.stderr)
        return 1

    print("\nVALIDATION PASSED: 100% OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
