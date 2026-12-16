# ark Rosetta Reference Suite

20 reference programs implemented cleanly and idiomatically in **`ark` v0.2**, **C99**, and **Rust**, exercising the full language surface of `ark` v0.2 with strict byte-for-byte output parity and zero-warning compilation across all three toolchains.

## Running the Suite

```bash
# Run all 20 cases across ark, C99, and Rust
.venv/bin/python rosetta/run.py

# Run with tree-shaking verification and generate RESULTS.md + results.json
.venv/bin/python rosetta/run.py --report --check-tree-shake

# Run a single case
.venv/bin/python rosetta/run.py --case 09_json_kv

# Run a subset of languages
.venv/bin/python rosetta/run.py --langs ak,c
```

## Compilation Flags Enforced

- **`ark`**: `compiler/ark build --werror` (`-O3` and `--small` for size measurement)
- **C99**: `gcc -O3 -std=c99 -D_POSIX_C_SOURCE=200809L -Wall -Wextra -Werror`
- **Rust**: `rustc -O --edition 2021 -D warnings`

Every case must exit with `expected_exit` and match `expected.out` byte-for-byte.

## Cases

| # | Case | Category | Key `ark` v0.2 Features Exercised |
|---|---|---|---|
| 01 | `01_sieve` | algorithms | `new [n]byte`, slices, loops, `push`, list comprehension, `join` |
| 02 | `02_fibonacci_memo` | algorithms | recursion, `map[int]long`, `in`, `long` |
| 03 | `03_rle` | encoding | `[]byte`, `push`, `str(buf)`, `digit`, error propagation |
| 04 | `04_wordfreq` | text | `lower`, `word`, `map[str]int`, `sort(a, cmp)`, structs |
| 05 | `05_ini_parser` | parsing | `trim`, slicing, `map[str]str`, `in`, interpolation |
| 06 | `06_stats` | math | `real`, `sort`, `extern "C" "m"` (`sqrt`), `{x:.2}` |
| 07 | `07_matrix_mul` | math | 64-bit `long`, `new [n]long`, `split`, nested loops |
| 08 | `08_csv_agg` | data | `lines`, `split`, `map[str]real`, `map[str]int`, `sort`, `{x:.2}` |
| 09 | `09_json_kv` | parsing | sum types (`Str \| Num \| Bool`), `match`, `map[str]Val` |
| 10 | `10_rpn_calc` | interpreters | stack `push`/slicing, `split`, `match`, `?`, `err`, `swap` |
| 11 | `11_log_filter` | text | `lines`, `split`, `map[str]int`, `sort`, `join` |
| 12 | `12_bfs_graph` | graphs | nested slices `[][]int`, queue, BFS path reconstruction |
| 13 | `13_dijkstra` | graphs | structs (`Edge`), weighted adjacency slices, `long` |
| 14 | `14_bst_ops` | data-structures | pointers `*Node`, `new Node`, `scope` arena, recursion |
| 15 | `15_grep_mini` | text | `read`, `lines`, `lower`, substring slicing, `for i, line` |
| 16 | `16_diff_lines` | text | `map[str]int`, set operations, `sort`, `join` |
| 17 | `17_base64` | encoding | bitwise ops (`<<`, `>>`, `&`, `\|`), `byte`, `[]byte`, roundtrip |
| 18 | `18_ffi_haversine` | ffi | `extern "C" "m"` (`sin`, `cos`, `sqrt`, `atan2`), structs |
| 19 | `19_mod_math` | modules | multi-file `use` (`vec`, `stats_mod`), private `_` fns, tree-shaking |
| 20 | `20_mod_pipeline` | modules | `use norm`, `use lib/fmt`, `scope`, `finally`, tree-shaking |

See [RESULTS.md](RESULTS.md) for the latest measured token counts, binary sizes, and timing metrics.
