# Real-LLM Evaluation (Phase 2): `ark` v0.2 vs `ark` v0.1 vs C99 vs Rust

Empirical Phase 2 evaluation (`ark` v0.2: multi-file `use` modules + formal tree-shaking + `map[K]V` + dynamic `push` + `lower`/`split`/`join`/`sort`/`str` + explicit `trim` docs) on the **same 5 unseen tasks** (`rle`, `wordfreq`, `matrix`, `ini`, `stats`) across **TWO live models** (`gemini-4-hydrogen-high` and `gemini-4-hydrogen-low`), with zero fabricated data.

## Methodology

- **Harness**: `benchmarks/llm_eval.py` via `agy -p <prompt> --model <model> --disable-slash-commands --output-format text`, always inside an empty `tempfile.TemporaryDirectory()`, with no repository access and no tools.
- **Spec provided to `ark` v0.2**: [spec/LLM_GUIDE.md](../spec/LLM_GUIDE.md) — **1,499 tokens** (`o200k_base`) / **1,496 tokens** (`cl100k_base`), 4,140 characters, 59 lines (vs 1,498 / 1,495 in v0.1). C and Rust received only the task statement.
- **Real compilers**:
  - **C99**: `gcc -O3 -std=c99 -D_POSIX_C_SOURCE=200809L -Wall -Wextra -o bin prog.c -lm`
  - **Rust**: `rustc -O -o bin prog.rs` (1.93.1, `std` only)
  - **ark v0.2**: `compiler/ark build --werror prog.ak -o bin` (zero warnings enforced)
- **Batteries executed** (`MAX_ITERS = 5`, `workers = 3`):
  - **Battery A (`gemini-4-hydrogen-high`)**: 5 live runs of `ark` v0.2 ([llm_eval_v2_high/results.json](llm_eval_v2_high/results.json), wall-clock `84.95 s`), compared directly against `ark` v0.1, C99, and Rust from [llm_eval_results/results.json](llm_eval_results/results.json).
  - **Battery B (`gemini-4-hydrogen-low`)**: 15 live runs (`c,rs,ak` × 5 tasks, [llm_eval_v2_low/results.json](llm_eval_v2_low/results.json), wall-clock `49.88 s`) on a lighter / low-reasoning model.

---

## Battery A — `gemini-4-hydrogen-high`: `ark` v0.2 vs `ark` v0.1 vs C99 vs Rust

### Per-Task Results (High)

*(Tokens in `o200k_base / cl100k_base`. Positive Δ = `ark` v0.2 used fewer tokens, measured on total output + errors.)*

| Task | Lang | Pass@1 | Pass@5 | Iters | Total Output (o200k / cl100k) | Errors (o200k) | Final Code (o200k / cl100k) | Δ v0.2 vs Lang (out+err) | LLM Time (s) | Binary (B) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `rle` | C99 | Yes | Yes | 1 | 1259 / 1258 | 0 | 1259 / 1258 | **+78.4%** | 21.09 | 16,544 |
| `rle` | Rust | Yes | Yes | 1 | 432 / 430 | 0 | 432 / 430 | **+37.0%** | 13.66 | 3,906,920 |
| `rle` | ark v0.1 | Yes | Yes | 1 | 470 / 468 | 0 | 470 / 468 | **+42.1%** | 50.97 | 17,176 |
| `rle` | **ark v0.2** | Yes | Yes | 1 | **272 / 272** | 0 | **272 / 272** | — | 37.69 | 17,160 |
| `wordfreq` | C99 | Yes | Yes | 1 | 1921 / 1917 | 0 | 1921 / 1917 | **+90.5%** | 35.58 | 16,800 |
| `wordfreq` | Rust | Yes | Yes | 1 | 369 / 365 | 0 | 369 / 365 | **+50.4%** | 13.34 | 3,936,480 |
| `wordfreq` | ark v0.1 | Yes | Yes | 1 | 705 / 704 | 0 | 705 / 704 | **+74.0%** | 80.67 | 21,432 |
| `wordfreq` | **ark v0.2** | Yes | Yes | 1 | **183 / 182** | 0 | **183 / 182** | — | 46.30 | 21,288 |
| `matrix` | C99 | Yes | Yes | 1 | 420 / 418 | 0 | 420 / 418 | **+40.0%** | 10.43 | 16,232 |
| `matrix` | Rust | Yes | Yes | 1 | 497 / 493 | 0 | 497 / 493 | **+49.3%** | 15.92 | 3,920,160 |
| `matrix` | ark v0.1 | Yes | Yes | 1 | 334 / 334 | 0 | 334 / 334 | **+24.6%** | 72.52 | 17,472 |
| `matrix` | **ark v0.2** | Yes | Yes | 1 | **252 / 252** | 0 | **252 / 252** | — | 51.84 | 21,440 |
| `ini` | C99 | Yes | Yes | 1 | 1770 / 1748 | 0 | 1770 / 1748 | **+86.8%** | 29.21 | 16,760 |
| `ini` | Rust | Yes | Yes | 1 | 719 / 710 | 0 | 719 / 710 | **+67.6%** | 22.92 | 3,946,640 |
| `ini` | ark v0.1 | Yes | Yes | 1 | 611 / 611 | 0 | 611 / 611 | **+61.9%** | 51.26 | 21,360 |
| `ini` | **ark v0.2** | Yes | Yes | 1 | **233 / 233** | 0 | **233 / 233** | — | 44.04 | 21,280 |
| `stats` | C99 | Yes | Yes | 1 | 793 / 788 | 0 | 793 / 788 | **+47.2%** | 21.89 | 16,704 |
| `stats` | Rust | Yes | Yes | 1 | 483 / 482 | 0 | 483 / 482 | **+13.3%** | 14.83 | 3,960,536 |
| `stats` | ark v0.1 | Yes | Yes | 1 | 390 / 386 | 0 | 390 / 386 | -7.4% *(final +50.3%)* | 58.49 | 17,400 |
| `stats` | **ark v0.2** | **No** | Yes | **2** | **388 / 388** | **31** | **194 / 194** | — | 37.13 | 17,408 |

### Aggregate Totals — High (5 Tasks)

| Language | Pass@1 | Pass@5 | Total Iters | Final Code (o200k / cl100k) | Total Output + Retries (o200k / cl100k) | Error Tokens (o200k) | Output + Errors (o200k / cl100k) | Avg / Total LLM Time | Avg Binary |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **C99** | 5/5 (100%) | 5/5 (100%) | 5 | 6163 / 6129 | 6163 / 6129 | 0 | 6163 / 6129 | 23.64 s / 118.20 s | 16.2 KB (16,608 B) |
| **Rust** | 5/5 (100%) | 5/5 (100%) | 5 | 2500 / 2480 | 2500 / 2480 | 0 | 2500 / 2480 | 16.13 s / 80.67 s | 3.75 MB (3,934,147 B) |
| **ark v0.1** | 5/5 (100%) | 5/5 (100%) | 5 | 2510 / 2503 | 2510 / 2503 | 0 | 2510 / 2503 | 62.78 s / 313.91 s | 18.5 KB (18,968 B) |
| **ark v0.2** | **4/5 (80%)** | **5/5 (100%)** | **6** | **1134 / 1133** | **1328 / 1327** | **31** | **1359 / 1358** | **43.40 s / 217.00 s** | **19.3 KB (19,715 B)** |

### Spec Cost and Break-Even — High (`o200k / cl100k`)

Spec card `ark` v0.2: **1,499 / 1,496 tokens** (later tightened to 1,439 / 1,438 in `AGENT_SPEC.md`).

| Scenario (High) | `ark` v0.2 (o200k / cl100k) | vs C99 | vs Rust | vs `ark` v0.1 |
|---|---:|---:|---:|---:|
| **Final code** | 1134 / 1133 | **+81.6% / +81.5%** | **+54.6% / +54.3%** | **+54.8% / +54.7%** |
| **Amortized (output + errors, no spec)** | 1359 / 1358 | **+77.9% / +77.8%** (-4804 / -4771 tok) | **+45.6% / +45.2%** (-1141 / -1122 tok) | **+45.9% / +45.7%** (-1151 / -1145 tok) |
| **Cold-start (5 tasks + spec 1×)** | 2858 / 2854 | **+53.6% / +53.4%** (-3305 / -3275 tok) | **-14.3% / -15.1%** (+358 / +374 tok) | **-13.9% / -14.0%** (+348 / +351 tok) |
| **Avg savings / task (out+err)** | — | **960.8 / 954.2 tok** | **228.2 / 224.4 tok** | **230.2 / 229.0 tok** |
| **Spec break-even** | — | **1.56 / 1.57 tasks** | **6.57 / 6.67 tasks** | **6.51 / 6.53 tasks** |

*Note on the single failure in Battery A (`stats`, iter 1):* the model literally emitted `err ["missing input file"]` because `spec/LLM_GUIDE.md` used bracket notation for optional arguments (`err ["msg"]`). The compiler emitted two exact 1-line diagnostics (`E2@2:6 want int or str got [1]str` / `E2@11:6 want int or str got [1]str`, **31 tokens total**), and the model fixed it immediately on attempt 2 in `9.59 s`. Even paying for the full retry + error tokens (`388 + 31 = 419` tokens), `ark` v0.2 still beat Rust (`483` tokens) by **+13.3%** on that task.

---

## Battery B — `gemini-4-hydrogen-low`: `ark` v0.2 vs C99 vs Rust

Critical test on a lighter (low-reasoning) model to verify whether `ark`'s advantage holds when the model cannot spend ~60 s of *high thinking* per task.

### Per-Task Results (Low)

| Task | Lang | Pass@1 | Pass@5 | Iters | Total Output (o200k / cl100k) | Errors (o200k) | Final Code (o200k / cl100k) | Δ `ark` vs Lang (o200k) | LLM Time (s) | Binary (B) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `rle` | C99 | Yes | Yes | 1 | 961 / 961 | 0 | 961 / 961 | **+81.3%** | 11.87 | 16,496 |
| `rle` | Rust | Yes | Yes | 1 | 426 / 425 | 0 | 426 / 425 | **+57.7%** | 9.59 | 3,907,744 |
| `rle` | **ark v0.2** | Yes | Yes | 1 | **180 / 180** | 0 | **180 / 180** | — | 12.71 | 17,184 |
| `wordfreq` | C99 | Yes | Yes | 1 | 1489 / 1464 | 0 | 1489 / 1464 | **+88.2%** | 13.53 | 16,768 |
| `wordfreq` | Rust | Yes | Yes | 1 | 304 / 300 | 0 | 304 / 300 | **+42.1%** | 7.95 | 3,939,480 |
| `wordfreq` | **ark v0.2** | Yes | Yes | 1 | **176 / 175** | 0 | **176 / 175** | — | 8.91 | 21,264 |
| `matrix` | C99 | Yes | Yes | 1 | 409 / 407 | 0 | 409 / 407 | **+64.8%** | 7.28 | 16,232 |
| `matrix` | Rust | Yes | Yes | 1 | 379 / 376 | 0 | 379 / 376 | **+62.0%** | 6.95 | 3,916,384 |
| `matrix` | **ark v0.2** | Yes | Yes | 1 | **144 / 145** | 0 | **144 / 145** | — | 8.46 | 21,320 |
| `ini` | C99 | Yes | Yes | 1 | 1206 / 1206 | 0 | 1206 / 1206 | **+84.7%** | 10.71 | 16,832 |
| `ini` | Rust | Yes | Yes | 1 | 506 / 500 | 0 | 506 / 500 | **+63.6%** | 7.52 | 3,942,928 |
| `ini` | **ark v0.2** | Yes | Yes | 1 | **184 / 184** | 0 | **184 / 184** | — | 8.53 | 21,240 |
| `stats` | C99 | Yes | Yes | 1 | 783 / 779 | 0 | 783 / 779 | **+81.2%** | 7.67 | 16,672 |
| `stats` | Rust | Yes | Yes | 1 | 398 / 398 | 0 | 398 / 398 | **+63.1%** | 7.50 | 3,959,112 |
| `stats` | **ark v0.2** | Yes | Yes | 1 | **147 / 147** | 0 | **147 / 147** | — | 6.78 | 17,408 |

### Aggregate Totals — Low (5 Tasks)

| Language | Pass@1 | Pass@5 | Total Iters | Final Code (o200k / cl100k) | Total Output + Retries (o200k / cl100k) | Error Tokens | Avg / Total LLM Time | Avg Binary |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **C99** | 5/5 (100%) | 5/5 (100%) | 5 | 4848 / 4817 | 4848 / 4817 | 0 | 10.21 s / 51.06 s | 16.2 KB (16,600 B) |
| **Rust** | 5/5 (100%) | 5/5 (100%) | 5 | 2013 / 1999 | 2013 / 1999 | 0 | 7.90 s / 39.51 s | 3.75 MB (3,933,130 B) |
| **ark v0.2** | **5/5 (100%)** | **5/5 (100%)** | **5** | **831 / 831** | **831 / 831** | **0** | **9.08 s / 45.39 s** | **19.2 KB (19,683 B)** |

### Spec Cost and Break-Even — Low (`o200k / cl100k`)

| Scenario (Low) | `ark` v0.2 (o200k / cl100k) | vs C99 | vs Rust |
|---|---:|---:|---:|
| **Amortized / cached** (no spec per task) | 831 / 831 | **+82.9% / +82.7%** (-4017 / -3986 tok) | **+58.7% / +58.4%** (-1182 / -1168 tok) |
| **Cold-start (5 tasks + spec 1×)** | 2330 / 2327 | **+51.9% / +51.7%** (-2518 / -2490 tok) | **-15.7% / -16.4%** (+317 / +328 tok) |
| **Avg savings / task** | — | **803.4 / 797.2 tok** | **236.4 / 233.6 tok** |
| **Spec break-even** | — | **1.87 / 1.88 tasks** | **6.34 / 6.40 tasks** |

---

## Comparative & Honest Analysis

### 1. Surgical `core/` v0.2 additions eliminated the gap vs Rust
- In `ark` v0.1 (`high`), `ark` tied Rust (`2,510` vs `2,500` tokens, `-0.4%`) because it had to reimplement hash tables, `sort`, `lower`, `split`, and dynamic buffers by hand.
- With `ark` v0.2 (`map[K]V`, `push`, `lower`, `split`, `join`, `sort`, `str(x)`, and documented `trim`):
  - **High**: final code dropped from `2,510` to **`1,134` tokens (-54.8%)**, beating Rust on **5/5 tasks** by **+54.6%** in final code and **+45.6%** even including the retry and errors on `stats` (`1,359` vs `2,500`).
  - **Low**: `ark` v0.2 emitted only **`831` tokens** across all 5 tasks (**166 tok/task**), beating Rust on **5/5 tasks** by **+58.7%** (`831` vs `2,013`) and C99 by **+82.9%** (`831` vs `4,848`).
  - Biggest drops matched the v0.1 diagnosis:
    - `wordfreq` (High): `705 -> 183` tokens (**-74.0%**)
    - `ini` (High): `611 -> 233` tokens (**-61.9%**)
    - `rle` (High): `470 -> 272` tokens (**-42.1%**)
    - `stats` (High final): `390 -> 194` tokens (**-50.3%**)

### 2. Lighter model (`gemini-4-hydrogen-low`): 100% Pass@1 and faster than C
- **Pass@1 = 5/5 (100%)** in `ark` v0.2 (matching C and Rust), 0 compile errors, 0 warnings under `--werror`, 0 ICEs.
- **Avg latency (Low)**: Rust `7.90 s`, **`ark` v0.2 `9.08 s`**, C99 `10.21 s` — **11.1% faster than C99** and only `+1.18 s` behind Rust, because generating 60%–83% fewer output tokens offsets nearly all spec-reading overhead.
- In `high`, `ark` latency dropped from `62.78 s` (v0.1) to `43.40 s` (v0.2, `-30.9%`), though it remains `2.69×` slower than Rust (`16.13 s`), indicating extra hidden *thinking* tokens.

### 3. Real Limitations
1. **Cold-start on a small 5-task batch still does not pay off the spec vs Rust**: break-even is **~6.3–6.6 tasks** vs Rust (down from *never* in v0.1) and **1.56–1.87 tasks** vs C99.
2. **High Pass@1 dipped to 4/5 (80%)** due to `err ["msg"]` bracket notation in the compressed spec (fixed to `err / err "msg"` in Phase 3 / `AGENT_SPEC.md`; original run kept intact here).
3. **Internal thinking tokens are not exposed by `--output-format text`**: relevant in `high` (`43.4 s` vs `16.1 s` Rust), negligible in `low` (`9.08 s` vs `7.90 s` Rust).
4. **5 self-contained CLI tasks**: this benchmark does not measure large multi-crate Rust systems or thread-safety/borrow-checker guarantees that `ark` intentionally omits.

## Objective Verdict

1. **vs C99: VALIDATED BY A WIDE MARGIN ON BOTH MODELS.** **+77.9% (High) / +82.9% (Low)** amortized, **+51.9% to +53.6%** cold-start over 5 tasks (break-even **1.56–1.87 tasks**), ~19 KB binaries.
2. **vs Rust: VALIDATED IN AMORTIZED TOKEN EFFICIENCY ON BOTH MODELS.** **+45.6% (High) / +58.7% (Low)**, winning **5/5 tasks** on both models, **~200× smaller binaries** (`19.2 KB` vs `3.75 MB`), **100% Pass@1** on `low`, and spec break-even at **~6.3–6.6 tasks**.
