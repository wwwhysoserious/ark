# Real-LLM Evaluation (v0.1): `ark` v0.1 vs C99 vs Rust

Empirical evaluation with a live LLM across **5 unseen tasks** (absent from `benchmarks/cases/`) to test, with zero fabricated data, whether an agent writing `ark` v0.1 solely from a compact spec card actually saves tokens and iterations compared to C99 and Rust.

## Methodology

- **Model**: `gemini-4-hydrogen-high` via `agy -p <prompt> --model gemini-4-hydrogen-high --disable-slash-commands --output-format text`, run in an empty `tempfile.TemporaryDirectory()`, with no repository access and explicit instructions not to use tools and to reply only with a single fenced code block.
- **Spec provided to `ark`**: [spec/LLM_GUIDE.md](../spec/LLM_GUIDE.md) — **1,498 tokens** in `o200k_base` / **1,495 tokens** in `cl100k_base` (4,282 characters, 58 lines). C and Rust received only the identical task specification.
- **Real compilers**:
  - **C99**: `gcc -O3 -std=c99 -D_POSIX_C_SOURCE=200809L -Wall -Wextra -o bin prog.c -lm`
  - **Rust**: `rustc -O -o bin prog.rs` (1.93.1, `std` only)
  - **ark**: `compiler/ark build --werror prog.ak -o bin` (MVP v0.1, untouched during the benchmark)
- **Loop**: up to `MAX_ITERS = 5` attempts per `(task, language)` = 15 live runs in parallel (`max_workers=3`, wall-clock duration `202.57 s`). On compile failure or stdout mismatch, the previous code and exact error/diff are fed back to the model.
- **Unseen tasks**:
  1. `rle` — Multi-digit Run-Length Encoding + Decoding of `args[1]` with roundtrip check (`<enc> <len> <OK|FAIL>`).
  2. `wordfreq` — Case-insensitive ASCII alphanumeric word frequency counter on `args[1]`, top 5 descending (ASCII tie-break).
  3. `matrix` — Read $N \times N$ integer matrix from `args[1]`, compute $P = M \cdot M$ in 64-bit integers + trace (`trace=...`).
  4. `ini` — Simple INI parser (`[sec]`, `k = v` on first `=`, `#` comments, key overwrite) on `args[1]` + `sec.key` queries in `args[2]`.
  5. `stats` — Read floating-point numbers from `args[1]`, print `n=... min=... max=... mean=... median=...` to 2 decimal places.
- **Raw artifacts**: [llm_eval_results/results.json](llm_eval_results/results.json) and all 15 generated programs in `benchmarks/llm_eval_results/`.

## Per-Task Results

Tokens measured with `tiktoken` (`o200k_base` / `cl100k_base`). Since all 15 runs passed on the first try, `total_output_tokens == final_code_tokens` and `total_error_tokens == 0` across the table.

| Task | Lang | Pass@1 | Pass@5 | Iters | Total Output (o200k / cl100k) | Errors (o200k) | Final Code (o200k / cl100k) | Δ `ark` vs Lang (o200k) | LLM Time (s) | Binary (B) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `rle` | C | Yes | Yes | 1 | 1259 / 1258 | 0 | 1259 / 1258 | **+62.7%** | 21.09 | 16,544 |
| `rle` | Rust | Yes | Yes | 1 | 432 / 430 | 0 | 432 / 430 | -8.8% | 13.66 | 3,906,920 |
| `rle` | **ark** | Yes | Yes | 1 | **470 / 468** | 0 | **470 / 468** | — | 50.97 | 17,176 |
| `wordfreq` | C | Yes | Yes | 1 | 1921 / 1917 | 0 | 1921 / 1917 | **+63.3%** | 35.58 | 16,800 |
| `wordfreq` | Rust | Yes | Yes | 1 | 369 / 365 | 0 | 369 / 365 | **-91.1%** | 13.34 | 3,936,480 |
| `wordfreq` | **ark** | Yes | Yes | 1 | **705 / 704** | 0 | **705 / 704** | — | 80.67 | 21,432 |
| `matrix` | C | Yes | Yes | 1 | 420 / 418 | 0 | 420 / 418 | **+20.5%** | 10.43 | 16,232 |
| `matrix` | Rust | Yes | Yes | 1 | 497 / 493 | 0 | 497 / 493 | **+32.8%** | 15.92 | 3,920,160 |
| `matrix` | **ark** | Yes | Yes | 1 | **334 / 334** | 0 | **334 / 334** | — | 72.52 | 17,472 |
| `ini` | C | Yes | Yes | 1 | 1770 / 1748 | 0 | 1770 / 1748 | **+65.5%** | 29.21 | 16,760 |
| `ini` | Rust | Yes | Yes | 1 | 719 / 710 | 0 | 719 / 710 | **+15.0%** | 22.92 | 3,946,640 |
| `ini` | **ark** | Yes | Yes | 1 | **611 / 611** | 0 | **611 / 611** | — | 51.26 | 21,360 |
| `stats` | C | Yes | Yes | 1 | 793 / 788 | 0 | 793 / 788 | **+50.8%** | 21.89 | 16,704 |
| `stats` | Rust | Yes | Yes | 1 | 483 / 482 | 0 | 483 / 482 | **+19.3%** | 14.83 | 3,960,536 |
| `stats` | **ark** | Yes | Yes | 1 | **390 / 386** | 0 | **390 / 386** | — | 58.49 | 17,400 |

*(Positive Δ = `ark` used fewer tokens; negative Δ = `ark` used more tokens. Zero compiler warnings across all 15 builds.)*

## Aggregate Totals (5 Tasks)

| Language | Pass@1 | Pass@5 | Total Iters | Final Code (o200k / cl100k) | Total Output + Retries (o200k / cl100k) | Error Tokens | Avg / Total LLM Time | Avg Binary |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **C99** | 5/5 (100%) | 5/5 (100%) | 5 | 6163 / 6129 | 6163 / 6129 | 0 | 23.64 s / 118.20 s | 16.2 KB (16,608 B) |
| **Rust** | 5/5 (100%) | 5/5 (100%) | 5 | 2500 / 2480 | 2500 / 2480 | 0 | 16.13 s / 80.67 s | 3.75 MB (3,934,147 B) |
| **ark v0.1** | 5/5 (100%) | 5/5 (100%) | 5 | **2510 / 2503** | **2510 / 2503** | 0 | 62.78 s / 313.91 s | 18.5 KB (18,968 B) |

## Spec Cost (`spec/LLM_GUIDE.md`) and Break-Even

The v0.1 spec card costs **1,498 tokens (`o200k_base`) / 1,495 tokens (`cl100k_base`)**.

| Scenario | `ark` (o200k / cl100k) | vs C99 (o200k / cl100k) | vs Rust (o200k / cl100k) |
|---|---:|---:|---:|
| **Amortized / cached** (excluding spec per task) | 2510 / 2503 | **+59.3% / +59.2%** (saves 3653 / 3626 tok) | **-0.4% / -0.9%** (+10 / +23 tok worse) |
| **Cold-start (5 tasks, spec 1×)** | 4008 / 3998 | **+35.0% / +34.8%** (saves 2155 / 2131 tok) | **-60.3% / -61.2%** (+1508 / +1518 tok worse) |
| **Avg savings per task** | — | **+730.6 / +725.2 tok/task** | **-2.0 / -4.6 tok/task** |
| **Spec break-even** | — | **2.05 tasks** (o200k) / **2.06 tasks** (cl100k) | **Never** on this task mix |

*Task-type sensitivity (vs Rust, `o200k_base`):*
- On the 3 tasks where Rust does not have an overwhelming `std` collection shortcut (`matrix`, `ini`, `stats`), `ark` beats Rust consistently: **1,335 vs 1,699 tokens (+21.4%, saving 121.3 tok/task; break-even 12.3 tasks)**.
- On the 2 tasks dominated by `std` collections/builders (`wordfreq`, `rle`), Rust beats `ark` decisively: **801 vs 1,175 tokens (-46.7% for `ark`)**.

## Honest Analysis of Friction, Gaps, and Observed Behavior

### 1. Zero compile or runtime failures — compiler and Spec Card held up
- **15/15 Pass@1**, 0 compile errors, 0 warnings (including `--werror` in `ark`), 0 compiler ICEs in `arkc` v0.1.
- The LLM correctly applied `ark`'s unusual rules on the first try: 1-space indentation, implicit `main`, `read(args[1])?.lines`, `new [n]T`, `swap`, `elif`, `and`/`or`/`not`, `{min_v:.2}` interpolation, explicit `ret` inside `if`, and `long`/`real`/`byte` typing.

### 2. Why `ark` lost its ~42.6% Phase 0 advantage vs Rust
In Phase 0 (`benchmarks/RESULTS.md`), the 10 cases used equivalent hand-written algorithms across all three languages (for example, `hashmap.rs` also implemented a hash table by hand). When a live LLM solves new tasks in Rust **unconstrained**, it uses `std` directly:
- **`wordfreq` (biggest gap: 705 vs 369 tokens)**: `wordfreq_rs.rs` solves everything in 45 lines with `HashMap`, `Vec::push`, `to_ascii_lowercase()`, and `sort_unstable_by`. Without a map, `sort`, `lower`, or dynamic vector in `core/` v0.1, the LLM hand-wrote an FNV-1a open-addressing hash table with dynamic resizing and top-5 insertion sort in `wordfreq_ak.ak` (94 lines; ~480 tokens of pure boilerplate).
- **`rle` (470 vs 432 tokens)**: Rust builds strings in one pass with `String::push` + `write!`. Without a dynamic buffer/builder in `core/`, the LLM wrote manual int-to-ASCII conversion with `swap` and a 2-pass decoder.
- **`stats` (390 vs 483 tokens)**: even while hand-writing a complete $O(n \log n)$ heapsort (`sift_down` + `sort_reals`, 24 lines), `ark`'s syntactic conciseness still beat Rust by 19.3% and C by 50.8%.

### 3. Real gap spotted in `spec/LLM_GUIDE.md`
In `ini_ak.ak` (611 tokens), the LLM wrote its own `is_ws` and `trim_ws` helpers (~90 tokens) even though `trim(s str) str` existed in `core/`, because the compressed spec card did not specify which whitespace characters `trim` strips.

### 4. Hidden reasoning cost (latency)
Output token counts do **not** capture internal *thinking* tokens from `gemini-4-hydrogen-high` (not exposed by `--output-format text`), but latency reveals the cognitive cost:
- **Rust**: avg **16.1 s/task**
- **C99**: avg **23.6 s/task**
- **ark**: avg **62.8 s/task** (**3.9×** slower than Rust, **2.7×** slower than C)

### 5. Defensive C style
In C99, the LLM generated defensive code (checked `malloc`/`realloc`/`fread`/`fclose`, manual dynamic buffers), which raised `ark`'s advantage vs C from 48.7% (Phase 0) to **59.3%**.

## Objective Verdict (v0.1)

1. **vs C99: VALIDATED WITH WIDE MARGIN.** `ark` v0.1 cuts LLM-generated code tokens by **59.3%** (amortized) and **35.0%** cold-start over 5 tasks (break-even **2.05 tasks**), 100% Pass@1 under `--werror`, with ~18.5 KB native binaries.
2. **vs Rust: REFUTED IN v0.1 AGGREGATE.** Across the 5 unseen tasks, `ark` v0.1 emitted **+0.4% more** code tokens than Rust (`2,510` vs `2,500`), **+60.3% more** cold-start, with no break-even and **3.9×** higher reasoning latency.
3. **Clear, actionable root cause**: `ark`'s syntax works (wins 3/5 tasks vs Rust by 15%–33% and achieves 100% Pass@1 from a 1,498-token spec), but `core/` v0.1 lacked `map`, `sort`, `push`, `split`, and `lower`. Addressing this in Phase 2 (`ark` v0.2) is evaluated in [LLM_EVAL_V2.md](LLM_EVAL_V2.md).
