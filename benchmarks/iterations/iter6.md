# iter6 (snapshot: iterations/iter6/*.ak)
Levers added: zero-init declaration lists (`n, o, b, q, e int`); call without parentheses for statements (`print "..."`, `swap a[i], a[s]`; the parenthesised form stays valid). C `csv` switched back to its most compact (pointer) form, identifiers aligned.
Result: A vs C 47.0%, vs Rust 41.8% (8 cases); 5 original vs Rust 40.9%.
