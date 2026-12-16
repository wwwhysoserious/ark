# core/ (prelude, Phase 0 specs)

Every `fn` line below is the *specification* of one core function: its signature, plus a note of at most 3 words ONLY where the name+types do not already say what the same-named libc / Rust std function does (iter10: the old prose contracts were removed; they were 55% of the spec tokens).
Methods are sugar: `x.f(y)` == `f(x, y)`; `x.f` == `f(x)`. The prelude is always visible (no `use`); only the functions a program
references are emitted (tree-shaking). `bench_tokens.py` counts each referenced spec line once per case (metric B).
Rule: a function lives here only if Rust std or libc has a reasonable equivalent (named in the comment).
