# Chapter 18: Pitfalls and limits

This chapter collects, in one place, the things that surprise people and the things `ark` v0.2 does not do. Nothing here is hidden elsewhere in the book as a feature: if something is missing from the language, it is listed here.

## Surprising but intended

| You write | What happens | Why |
|---|---|---|
| `1 / 2` | `0` | integer division truncates toward zero |
| `a = 255` for a `byte`, then `a++` | `0` | integers wrap, no overflow check |
| `print -x` | `E5 print is a function, call it`: parsed as `print - x` | paren-less call arguments must start with a literal or a name |
| `print real(x)`, `print int(s)` | `S4` | type names are keywords, so they cannot start a paren-less argument |
| `print [1, 2]`, `print *s` | `S4` / `E1` | `[` and `*` after a name start an index or a product |
| `s[i]` | a number (`byte`) | there is no character type; use `s[i..i + 1]` for text |
| `x = ...` inside `if` | local to the block | blocks scope variables; declare before the block |
| `b = a` for a struct | both names share one object | structs are references |
| `a == b` for structs | identity, not field equality | same reason |
| `for v in xs` then `v = 0` | writes into `xs` | the loop variable aliases the element |
| `m["k"]` for an absent key | `0` / `""` and nothing is inserted | maps return the zero value |
| `print(3.5 * 1000000.0)` | `3.5e+06` | `real` prints with `%g` (six significant digits) |
| `int("3000000000")` | wraps to a negative number | no range check in the `int` parser |
| `upper(s)` on a literal | crash | it rewrites bytes in place |

## Things that look like they should work and do not

- **No `else if`** (use `elif`), **no `&&` `||` `!`**, no `for (;;)` syntax, no `while ... else`, no `switch` fallthrough.
- **No chained comparisons**: `a < b < c` is a syntax error.
- **No negative indices**: `s[-1]` is `B1` for constants and a trap otherwise.
- **No `pop`, no `delete`, no `insert`, no `remove`** on slices or maps. Take sub-slices, or build a new collection.
- **No step in ranges**: `0..10..2` does not exist; use `while`.
- **No comprehension filters**: `[x for x in xs if c]` is a syntax error.
- **No multiple return values**: return a struct.
- **No first-class functions**: a function name is not a value (`E5`). The one exception is the comparison function passed to `sort`. There are no closures or lambdas.
- **No hex, octal, binary literals** and no `_` digit separators: `0xFF` is `S6`.
- **No character type**: `'a'` is a `byte`.
- **No UTF-8 awareness**: `.len` counts bytes, `lower`/`upper`/`alpha` handle ASCII only.
- **No `static`/`const`/immutable variables**, no global constants other than top-level variables of the main file.
- **No generics syntax**: untyped parameters are implicit generics, but there are no type parameters, and no way to restrict them.
- **No operator overloading**, interfaces, methods declared inside types, or inheritance. UFCS (`x.f()`) calls ordinary functions.
- **No threads, no async, no signals**: use `extern "C"` for that.
- **No standard input function.** Read files named in `args`. `./prog < in.txt` works because `/dev/stdin` is then a regular file; a pipe does not.
- **No directory, time, random, environment or process APIs** in the prelude. Reach them through `extern "C"` (`rand`, `getpid`, ...).
- **No string formatting widths** (`{x:5}`), only `{x:.N}` for reals.

## Compiler behaviour to know about

- **Uncalled functions are not checked.** The compiler only analyses functions that the program can reach, so a type error in a function nothing calls is not reported until you call it (typed signatures included). The same is true of generic functions: they are checked per call.
- **Statement `match` without `else:` is accepted** over numbers and strings (the unmatched case does nothing). The grammar requires `else:` only when `match` is an expression. Sum types must still be exhaustive.
- **Module-level variables** in imported modules are not visible. Use zero-argument functions as constants.
- **Follow-on diagnostics.** After the first error in a statement the compiler may report a second one that is only a consequence (`E2 want value got void`, or a phantom `S3` position). Fix the first line and rebuild.
- **`ark` has no `run` command and no interpreter.** Build, then run the binary.
- **One C compiler step.** `clang` or `gcc` must be installed. `--werror` turns any C warning into `C1`; every example in this book builds with it.
- **FFI prototypes are your responsibility.** A prototype that conflicts with a standard header or builtin (`getenv`, `memset`, anything variadic) fails or warns in C ([chapter 12](12_ffi_with_c.md)).

## Safety limits (stated plainly)

- No ownership, no borrow checking, no data-race freedom. Two names may alias the same data.
- The escape check `M1` is a static, conservative rule about `scope` arenas, not a soundness proof ([chapter 10](10_memory.md)).
- Integer overflow wraps; division by zero is not checked; `nil` is not checked on dereference; `--no-bounds` removes the bounds checks.
- The default arena never frees; long-running code must use `scope`.
- Deep recursion overflows the C stack with no diagnostic.
- `sort` is not stable, and an inconsistent comparison function gives an unspecified order.

## Exit statuses you may see

| Status | Meaning |
|---|---|
| 0 | the program finished (or `ret 0`) |
| `N` | `ret N` at top level |
| 1 | a failure reached the top level, or `err` |
| 134 | `SIGABRT` after `index out of bounds` |
| 132 | `SIGILL` from an integer division by zero |
| 139 | `SIGSEGV` (nil dereference, or `upper` on read-only data) |

## Common mistakes

> **Common mistakes**
>
> - **Assuming a feature from another language exists.** If it is not in the cheatsheet, check this list first.
> - **Trusting a clean build as a safety proof.** It only means the checks that exist passed.
> - **Using `ark` where you need threads, a large ecosystem or strong guarantees.** It is a compact tool for small, single-threaded programs.

## Exercises

1. Write the loop `for i in 0..10..2` in valid `ark` (even numbers below 10).
2. Replace `[x for x in xs if x > 2]` with working code.
3. Give an `ark` replacement for `s[-1]`.

<details>
<summary>Solutions</summary>

**1.**

```ark
i = 0
while i < 10
 print i
 i += 2
```

```output
0
2
4
6
8
```

**2.**

```ark
xs = [1, 2, 3, 4]
out []int
for x in xs
 if x > 2 out.push(x)
print out.len
```

```output
2
```

**3.**

```ark
s = "abc"
print s[s.len - 1]
```

```output
99
```

</details>

---

Previous: [Chapter 17](17_ark_for_C_Rust_Python_users.md) | [Contents](README.md)
