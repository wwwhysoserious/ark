# Index

Alphabetical index of keywords, operators, prelude functions, diagnostic codes and terms. Each entry links to the chapter(s) that explain it.

## Keywords (all 33)

| Keyword | Meaning | Chapters |
|---|---|---|
| `and` | logical and, short-circuit | [4](04_operators.md) |
| `bool` | boolean type | [2](02_types_and_variables.md) |
| `break` | leave the innermost loop | [5](05_control_flow.md) |
| `byte` | 8-bit unsigned type | [2](02_types_and_variables.md), [3](03_strings_and_text.md) |
| `continue` | next loop iteration | [5](05_control_flow.md) |
| `elif` | else-if branch | [5](05_control_flow.md) |
| `else` | alternative branch; error fallback; match default | [5](05_control_flow.md), [9](09_errors.md) |
| `err` | fail the current function | [9](09_errors.md) |
| `extern` | declare C functions | [12](12_ffi_with_c.md) |
| `false` | boolean literal | [2](02_types_and_variables.md) |
| `finally` | run a statement at block exit | [10](10_memory.md) |
| `fn` | declare a function | [6](06_functions.md) |
| `for` | loops | [5](05_control_flow.md) |
| `if` | conditional; ternary | [4](04_operators.md), [5](05_control_flow.md) |
| `in` | membership; loop source | [4](04_operators.md), [5](05_control_flow.md) |
| `int` | 32-bit signed type; cast and parser | [2](02_types_and_variables.md), [13](13_prelude_reference.md) |
| `long` | 64-bit signed type | [2](02_types_and_variables.md) |
| `map` | ordered hash map type | [7](07_collections.md) |
| `match` | pattern matching | [5](05_control_flow.md), [8](08_structs_and_sum_types.md) |
| `new` | allocate zeroed memory | [7](07_collections.md), [8](08_structs_and_sum_types.md), [10](10_memory.md) |
| `nil` | null pointer / empty slice | [2](02_types_and_variables.md), [8](08_structs_and_sum_types.md) |
| `not` | logical negation | [4](04_operators.md) |
| `or` | logical or, short-circuit | [4](04_operators.md) |
| `real` | 64-bit float type; cast | [2](02_types_and_variables.md) |
| `ret` | return from a function (or exit main) | [1](01_hello_and_layout.md), [6](06_functions.md) |
| `scope` | arena block | [10](10_memory.md) |
| `str` | string type; conversion | [3](03_strings_and_text.md), [13](13_prelude_reference.md) |
| `true` | boolean literal | [2](02_types_and_variables.md) |
| `type` | declare a struct or sum type | [8](08_structs_and_sum_types.md) |
| `uint` | 32-bit unsigned type | [2](02_types_and_variables.md) |
| `ulong` | 64-bit unsigned type | [2](02_types_and_variables.md) |
| `use` | import a module | [11](11_modules.md) |
| `while` | conditional loop | [5](05_control_flow.md) |

## Operators and punctuation

| Form | Meaning | Chapters |
|---|---|---|
| `#` | comment | [1](01_hello_and_layout.md) |
| `+ - * / %` | arithmetic | [4](04_operators.md) |
| `..` | range and slice | [3](03_strings_and_text.md), [4](04_operators.md), [5](05_control_flow.md) |
| `<< >> & | ^` | shifts and bitwise operators | [4](04_operators.md) |
| `= += -= *= /= %= |= &= ^= or=` | assignment | [4](04_operators.md) |
| `== != < <= > >=` | comparison | [4](04_operators.md) |
| `? (postfix)` | propagate an error | [9](09_errors.md) |
| `S{f: v}` | struct literal | [8](08_structs_and_sum_types.md) |
| `T!` | fallible result type | [9](09_errors.md) |
| `[e for x in it]` | comprehension | [7](07_collections.md) |
| `a if c else b` | ternary | [4](04_operators.md) |
| `unary - * &` | negate, first element/dereference, address-of | [4](04_operators.md), [10](10_memory.md) |
| `x++  x--` | increment / decrement statements; a[i++] | [4](04_operators.md) |
| `x.f(y)` | method call (UFCS) | [6](06_functions.md) |
| `{expr}` | string interpolation | [3](03_strings_and_text.md) |

## Prelude functions

| Function | Chapters |
|---|---|
| `accept` | [13](13_prelude_reference.md) |
| `alpha` | [13](13_prelude_reference.md) |
| `args` | [1](01_hello_and_layout.md), [13](13_prelude_reference.md) |
| `byte` | [13](13_prelude_reference.md) |
| `close` | [13](13_prelude_reference.md) |
| `digit` | [13](13_prelude_reference.md) |
| `int` | [13](13_prelude_reference.md) |
| `join` | [7](07_collections.md), [13](13_prelude_reference.md) |
| `len` | [13](13_prelude_reference.md) |
| `lines` | [13](13_prelude_reference.md) |
| `listen` | [13](13_prelude_reference.md) |
| `long` | [13](13_prelude_reference.md) |
| `lower` | [13](13_prelude_reference.md) |
| `print` | [1](01_hello_and_layout.md), [13](13_prelude_reference.md) |
| `push` | [3](03_strings_and_text.md), [7](07_collections.md), [13](13_prelude_reference.md) |
| `read` | [13](13_prelude_reference.md) |
| `real` | [13](13_prelude_reference.md) |
| `recv` | [13](13_prelude_reference.md) |
| `send` | [13](13_prelude_reference.md) |
| `sort` | [7](07_collections.md), [13](13_prelude_reference.md) |
| `sorted` | [7](07_collections.md), [13](13_prelude_reference.md) |
| `split` | [7](07_collections.md), [13](13_prelude_reference.md) |
| `str` | [3](03_strings_and_text.md), [13](13_prelude_reference.md) |
| `swap` | [13](13_prelude_reference.md) |
| `trim` | [13](13_prelude_reference.md) |
| `uint` | [13](13_prelude_reference.md) |
| `ulong` | [13](13_prelude_reference.md) |
| `upper` | [13](13_prelude_reference.md) |
| `word` | [13](13_prelude_reference.md) |
| `write` | [13](13_prelude_reference.md) |

## Diagnostic codes

Every code is explained, with a failing program and a fix, in [chapter 14](14_error_catalog.md).

[`S1`](14_error_catalog.md#s1-invalid-character), [`S2`](14_error_catalog.md#s2-unterminated-string-or-interpolation), [`S3`](14_error_catalog.md#s3-indentation-error), [`S4`](14_error_catalog.md#s4-syntax-error), [`S5`](14_error_catalog.md#s5-invalid-escape-sequence), [`S6`](14_error_catalog.md#s6-malformed-or-overflowing-number), [`E1`](14_error_catalog.md#e1-undefined-name), [`E2`](14_error_catalog.md#e2-type-mismatch), [`E3`](14_error_catalog.md#e3-wrong-count), [`E4`](14_error_catalog.md#e4-duplicate-declaration), [`E5`](14_error_catalog.md#e5-wrong-kind-of-symbol), [`E6`](14_error_catalog.md#e6-unknown-field-or-method), [`E7`](14_error_catalog.md#e7-cannot-infer-type), [`E8`](14_error_catalog.md#e8-unhandled-error), [`E9`](14_error_catalog.md#e9--on-a-non-fallible-expression), [`E10`](14_error_catalog.md#e10-invalid-operator-or-operands), [`E11`](14_error_catalog.md#e11-invalid-ret), [`E12`](14_error_catalog.md#e12-invalid-or-non-exhaustive-match), [`E13`](14_error_catalog.md#e13-not-assignable), [`E14`](14_error_catalog.md#e14-breakcontinue-outside-a-loop), [`E15`](14_error_catalog.md#e15-used-before-declaration), [`E16`](14_error_catalog.md#e16-nothing-to-catch), [`B1`](14_error_catalog.md#b1-constant-index-out-of-range), [`B2`](14_error_catalog.md#b2-constant-slice-bounds-invalid), [`M1`](14_error_catalog.md#m1-arena-escape), [`X1`](14_error_catalog.md#x1-invalid-extern), [`U1`](14_error_catalog.md#u1-module-not-found), [`U2`](14_error_catalog.md#u2-import-cycle), [`U3`](14_error_catalog.md#u3-private-or-ambiguous-name), [`I1`](14_error_catalog.md#driver-and-internal-codes), [`C1`](14_error_catalog.md#driver-and-internal-codes), [`ICE`](14_error_catalog.md#driver-and-internal-codes)


## Terms

| Term | Meaning | Chapters |
|---|---|---|
| arena | memory region freed all at once | [10](10_memory.md) |
| escape (M1) | scoped value stored somewhere longer-lived | [10](10_memory.md), [14](14_error_catalog.md) |
| fallible | returns `T!` | [9](09_errors.md) |
| implicit generics | untyped parameters, one copy per argument types | [6](06_functions.md) |
| inline struct | struct stored by value inside a slice | [8](08_structs_and_sum_types.md) |
| module | an `.ak` file used with `use` | [11](11_modules.md) |
| prelude | always-visible built-in functions | [13](13_prelude_reference.md) |
| slice | pointer and length view | [7](07_collections.md) |
| sum type | one of several variants | [8](08_structs_and_sum_types.md) |
| trap | run-time abort, e.g. index out of bounds | [9](09_errors.md) |
| tree-shaking | only reachable functions are compiled | [11](11_modules.md) |
| truthiness | what counts as true in a condition | [2](02_types_and_variables.md) |
| UFCS | `x.f(y)` is `f(x, y)` | [6](06_functions.md) |
| variant | alternative of a sum type | [8](08_structs_and_sum_types.md) |

---

[Contents](README.md) | [Glossary](glossary.md)
