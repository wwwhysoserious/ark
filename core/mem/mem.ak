# core/mem: arenas and memory moves. `new`, `scope` and slicing are language constructs; the runtime is mem.c.
fn swap(a, b)  # intrinsic: exchanges two places
fn push(a, v)  # intrinsic: appends v to dynamic slice []T in ambient arena
