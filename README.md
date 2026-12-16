# `ark` (v0.2)

A compiled, C99-backed systems language designed to minimize LLM token consumption across code generation and compiler error-repair loops.

`ark` (`.ak`) compiles directly to portable C99 and invokes `gcc`/`clang -O3` (or `-Os -s` with `--small`). It uses arena-based memory (`scope`, `new`, `finally`), has no garbage collector, performs reachability-based tree-shaking so only referenced user and `core/` functions enter the emitted C99, emits single-line compiler diagnostics (`<COD>@<LIN>:<COL> <msg>`), and interoperates with C libraries via `extern "C"`.

Canonical agent reference (self-contained, **1,439** `o200k_base` / **1,438** `cl100k_base` tokens): [`AGENT_SPEC.md`](AGENT_SPEC.md).

## Repository Layout

- [`AGENT_SPEC.md`](AGENT_SPEC.md) — Canonical `ark` v0.2 specification for LLM agents (`< 1500` tokens in `o200k_base` and `cl100k_base`).
- `spec/` — Language grammar (`grammar.ebnf`), generated keyword token table (`keywords.md`), syntax A/B logs (`syntax_ab.md`), diagnostic catalog (`errors.md`), design rationale (`DESIGN.md`), and synchronized LLM spec card (`LLM_GUIDE.md`).
- `compiler/` — `ark` v0.2 CLI (`compiler/ark`) and compiler package (`compiler/arkc/`: lexer, parser, module loader, type/escape checker, reachability tree-shaker, C99 codegen) plus 58 unit/integration tests (`compiler/tests/`).
- `core/` — Partitioned, tree-shaken prelude signatures (`.ak`) and C99 runtime sections (`.c`) across `io`, `map`, `mem`, `str`, and `sys`.
- `rosetta/` — 20 reference programs implemented in `ark`, C99, and Rust with byte-for-byte stdout parity, multi-file module tree-shaking checks, and automated runner (`rosetta/run.py`, `rosetta/RESULTS.md`).
- `benchmarks/` — Token-budget benchmarks (`bench_tokens.py`, 10 cases in `cases/`, `RESULTS.md`) and reproducible real-LLM evaluations (`llm_eval.py`, `LLM_EVAL.md`, `LLM_EVAL_V2.md`).
- `dataset/` — 119-record compiler-verified JSONL dataset (`ark_all.jsonl`, `ark_train.jsonl`, `ark_eval.jsonl`) with deterministic builder (`build_dataset.py`) and mechanical validator (`validate_dataset.py`).

## Quickstart

Requires Python 3 (`.venv/bin/python` with `tiktoken` for benchmarks/dataset tools) and `gcc` or `clang`. Rust comparisons use standalone `rustc` (`~/.cache/rust/bin/rustc` or `rustc` on `PATH`).

```bash
# Type-check and validate syntax/modules/arena escapes (1-line diagnostics)
./compiler/ark check rosetta/01_sieve/main.ak

# Compile to a native -O3 binary, failing on any C99 warning
./compiler/ark build --werror rosetta/01_sieve/main.ak -o /tmp/sieve
/tmp/sieve 10000

# Compile a size-optimized stripped binary (-Os -s)
./compiler/ark build --werror --small rosetta/01_sieve/main.ak -o /tmp/sieve_small

# Inspect tree-shaken C99 output (also supports -I <dir> for module paths)
./compiler/ark emit-c rosetta/19_mod_math/main.ak
```

## Verified Benchmark Results (Phases 0–4)

All numbers below are mechanically measured with `tiktoken` (`o200k_base` / `cl100k_base`), real `gcc -O3` / `rustc -O` / `ark build --werror`, and live LLM executions.

| Benchmark / Suite | Scope | Metric (`o200k_base`) | Result |
|---|---|---|---|
| **Keywords** (`benchmarks/bench_tokens.py`) | 33/33 keywords | BPE tokens per keyword | **33/33 = 1 token** (both `o200k` & `cl100k`) |
| **Core 10-case budget** (`benchmarks/RESULTS.md`) | 10 programs (`csv`..`tree`) | Program tokens (Metric A) | **+48.7% vs C99**, **+42.6% vs Rust** |
| **Diagnostics** (`benchmarks/RESULTS.md`) | 3 shared error classes | Error + fix cycle tokens | **45 tok** vs **241** C99 (-81.3%) / **341** Rust (-86.8%) |
| **Rosetta suite** (`rosetta/RESULTS.md`) | **20/20** cases, byte-exact parity | Source tokens & binary size | **+55.0% vs C99**, **+32.7% vs Rust**; avg **20.2 KB** (`-O3`) / **15.5 KB** (`--small`) vs 16.5 KB C99 / 3.75 MB Rust |
| **Real LLM eval v0.2 — High** (`benchmarks/LLM_EVAL_V2.md`) | 5 unseen CLI tasks (`gemini-4-hydrogen-high`) | Output + error tokens (amortized) | **+77.9% vs C99**, **+45.6% vs Rust** (Pass@1 80%, Pass@5 100%, avg bin 19.3 KB) |
| **Real LLM eval v0.2 — Low** (`benchmarks/LLM_EVAL_V2.md`) | 5 unseen CLI tasks (`gemini-4-hydrogen-low`) | Output + error tokens (amortized) | **+82.9% vs C99**, **+58.7% vs Rust** (**100% Pass@1**, 0 errors, avg 9.08 s vs 10.21 s C99 / 7.90 s Rust) |
| **Agent spec** (`AGENT_SPEC.md`) | Full v0.2 reference + example | Spec token budget | **1,439** (`o200k_base`) / **1,438** (`cl100k_base`) |
| **Verified dataset** (`dataset/README.md`) | 119 JSONL chat records (102 train / 17 eval) | Mechanical compile & diag check | **119/119** `ark build --werror`, **29/29** exact `ark check` diagnostics, 0 split leakage |

## Honest Limitations

- **Cold-start spec break-even vs Rust**: Because LLMs do not have `ark` in pretraining weights, `AGENT_SPEC.md` (1,439 tokens) must be supplied in context. In the v0.2 real-LLM benchmarks, break-even is **1.56–1.87 tasks vs C99** (already winning +51.9% to +53.6% cold-start over 5 tasks), but **~6.3–6.6 tasks vs Rust** (cold-start over 5 tasks without prompt caching is -14.3% to -15.7% behind Rust).
- **Hidden reasoning latency on high-thinking models**: With `gemini-4-hydrogen-low`, `ark` was 11.1% faster than C99 (9.08 s vs 10.21 s) and close to Rust (7.90 s). With `gemini-4-hydrogen-high`, `ark` averaged 43.4 s vs 16.1 s for Rust, indicating extra internal thinking cost when coding in an out-of-distribution language.
- **No borrow checker or thread-safety model**: `ark` uses lexically scoped arenas with static escape checking (`M1`) and optional runtime bounds checks (`--no-bounds`). It intentionally omits Rust's borrow checker, lifetimes, and data-race prevention.
- **Compiler scope**: `arkc` v0.2 is a compact Python-hosted C99 transpiler targeting self-contained CLI tools and small multi-module programs, not a drop-in replacement for large multi-crate Rust or C ecosystems.

## Running All Validation Suites

```bash
# 1. Compiler unit & integration tests (58 tests)
PYTHONPATH=compiler .venv/bin/python -m unittest discover -s compiler/tests

# 2. Keyword 1-token gate & 10-case token budget report
.venv/bin/python benchmarks/bench_tokens.py all

# 3. 20-case Rosetta parity suite + C99 tree-shaking verification
.venv/bin/python rosetta/run.py --check-tree-shake

# 4. Dataset rebuild & independent mechanical validation (119/119 compile + 29/29 error checks)
.venv/bin/python dataset/build_dataset.py
.venv/bin/python dataset/validate_dataset.py
```
