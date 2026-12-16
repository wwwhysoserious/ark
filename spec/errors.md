# ark Compiler Diagnostics (`spec/errors.md`)

Every compiler error is emitted to `stderr` as a single line with no multi-line carets, source echoes, or stack traces, and causes a non-zero exit code (`1` for user/build errors, `2` for internal compiler errors):

```
<COD>@<LIN>:<COL> <msg>
```

- `<COD>`: short, stable alphanumeric error code (1 token in BPE tokenizers).
- `<LIN>:<COL>`: 1-based source line and column (`0:0` for whole-file or driver errors).
- `<msg>`: terse, single-line explanation.

## Error Codes

### Lexical & Syntax (`S1`–`S6`)

| Code | Meaning | Example |
|---|---|---|
| `S1` | Invalid / unexpected character | `S1@1:5 bad char '@'` |
| `S2` | Unterminated string, char, or `{...}` interpolation | `S2@1:10 unterminated string` |
| `S3` | Indentation error (mixed tabs/spaces, inconsistent dedent, >1 level jump) | `S3@2:1 mixed tab/space indent` |
| `S4` | Parse / syntax error | `S4@1:8 want ')' got end of line` |
| `S5` | Invalid escape sequence in string or char literal | `S5@1:8 bad escape \q` |
| `S6` | Malformed or overflowing numeric literal | `S6@1:5 bad number` |

### Semantic & Type Checking (`E1`–`E16`)

| Code | Meaning | Example |
|---|---|---|
| `E1` | Undefined variable, function, type, or arena | `E1@2:2 undefined count` |
| `E2` | Type mismatch or invalid conversion | `E2@2:10 want int got str` |
| `E3` | Wrong count of arguments, assignment values, or loop variables | `E3@4:2 want 2 args got 1` |
| `E4` | Duplicate declaration (function, type, variant, field, local) | `E4@3:1 duplicate fn foo` |
| `E5` | Symbol used with wrong kind (calling non-fn, fn/type as value) | `E5@2:1 x is not a function` |
| `E6` | Unknown struct field or UFCS method | `E6@3:3 Point has no field z` |
| `E7` | Cannot infer type (e.g., untyped `nil`) | `E7@1:5 cannot infer type of nil` |
| `E8` | Unhandled fallible result (`T!` without `?` or `else`) | `E8@1:1 unhandled error: use ? or else` |
| `E9` | `?` applied to non-fallible expression | `E9@2:8 ? needs a fallible call` |
| `E10` | Invalid operator / operand types, non-truthy condition, const div-by-zero | `E10@1:5 bad operands str - int` |
| `E11` | Invalid `ret` (missing value, unexpected value, or >1 values) | `E11@2:2 ret needs a value of type int` |
| `E12` | Invalid or non-exhaustive `match` / sum-type pattern | `E12@3:1 match not exhaustive: missing B` |
| `E13` | Expression is not assignable (not an lvalue) | `E13@1:1 not assignable` |
| `E14` | `break` or `continue` outside a loop | `E14@1:1 break outside loop` |
| `E15` | Top-level variable used before its declaration | `E15@1:5 x used before declaration` |
| `E16` | `else` handler on expression that neither fails nor traps | `E16@1:3 else has nothing to catch` |

### Static Bounds (`B1`–`B2`)

| Code | Meaning | Example |
|---|---|---|
| `B1` | Constant index `< 0` or `>= len` | `B1@2:7 index 3 >= len 3` |
| `B2` | Constant slice bounds negative, inverted (`lo > hi`), or `> len` | `B2@2:6 slice 2..1 is inverted` |

### Memory & Arenas (`M1`)

| Code | Meaning | Example |
|---|---|---|
| `M1` | Arena escape: pointer/slice/struct allocated in a `scope` escapes to a longer-lived variable, global, field, or return | `M1@3:6 escape: value does not outlive its scope` |

### FFI (`X1`)

| Code | Meaning | Example |
|---|---|---|
| `X1` | Invalid `extern` ABI, untyped extern parameter, or unsupported C FFI type | `X1@1:1 unknown extern abi "Rust"` |

### Modules (`U1`–`U3`)

| Code | Meaning | Example |
|---|---|---|
| `U1` | Imported module file not found (relative or `-I` paths) | `U1@1:1 module not found: util/missing` |
| `U2` | Cyclic module import (`use` cycle) | `U2@1:1 import cycle: a -> b -> a` |
| `U3` | Private symbol (`_name`) accessed outside its module, or ambiguous unqualified import | `U3@2:9 _priv is private in m` |

### Driver & Internal (`I1`, `C1`, `ICE`)

| Code | Meaning | Example |
|---|---|---|
| `I1` | Input file cannot be read | `I1@0:0 cannot read missing.ak` |
| `C1` | C99 backend compiler / linker failure (or warning under `--werror`) | `C1@0:0 no C compiler found` |
| `ICE` | Internal compiler error (bug in `arkc`; never prints a Python traceback) | `ICE@0:0 RuntimeError: ...` |
