# iter7 (final, snapshot: iterations/iter7/*.ak == benchmarks/cases/*/*.ak)
Levers added: bare `err` (code 1); inline single-statement loop bodies (`while s and alpha(s[0]) s++`).
Result: A vs C 47.3%, vs Rust 42.1% (8 cases, both tokenizers); B (spec of used core fns charged) vs C 31.0%, vs Rust 24.1%.
Stopped here: the remaining ideas (negative indexes, NUL-terminated str, operator-table closures, dense spacing) either break safety/readability or are the "tokens hacks" the rules forbid.
