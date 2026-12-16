#!/usr/bin/env python3
"""Per-line token cost (o200k) of a file: lines.py FILE. Cost of line = tokens(text up to this line) - tokens(text up to previous line)."""
import sys, tiktoken
e = tiktoken.get_encoding("o200k_base"); t = open(sys.argv[1]).read().split("\n"); prev = 0
for i in range(len(t)):
    n = len(e.encode("\n".join(t[: i + 1]) + ("\n" if i + 1 < len(t) else ""))); print(f"{n - prev:3d} {t[i]}"); prev = n
