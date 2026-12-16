# iter8 (anti-overfitting: +2 cases, no language change)
Added `tree` (BST with allocation, ambient `scope` arena, C frees explicitly, Rust Option<Box>) and `lex` (tokenizer with a sum type; C tagged struct, Rust enum). C and Rust baselines compiled (gcc -Wall -Wextra and rustc 2021, 0 warnings) with identical output. Ark sources written in iter7 notation. Core: `alnum` added (renamed `word` in iter10).
10 cases: A vs C 47.2%, vs Rust 40.8%; B 31.8% / 23.7%. The new cases are harder than the average (tree 33.3% / lex 37.1% vs Rust): adding them LOWERS the Rust figure by 1.3 points.
