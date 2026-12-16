# Chapter 16: Cheatsheet

One page. Everything here is explained, with examples, in the earlier chapters; the program at the end uses most of it and is verified by the compiler.

## Build

```text
ark build [--werror] [--small] [--no-bounds] [-I dir] [-l lib] file.ak -o prog
ark check file.ak        # diagnostics only
ark emit-c file.ak       # print the generated C99
```

## Layout

`1 space per level` | `# comment` | no `;` `{}` | one statement per line | body = block or one inline statement | top-level statements = program | `ret N` exits, `err "msg"` exits 1

## Types

| Type | Meaning | Type | Meaning |
|---|---|---|---|
| `int` `long` | i32 i64 | `uint` `ulong` | u32 u64 |
| `byte` | u8 (`'a'`) | `real` | f64 |
| `bool` | `true` `false` | `str` | byte string, `.len` |
| `[]T` | slice | `[N]T` | fixed array |
| `map[K]V` | ordered map | `*T` | pointer |

Variables: `x = 1` (infer) | `n, o int` (zero) | `x long = 5` (typed) | `xs []int = nil` | `a, b = b, a` | block scoped, mutable.
Casts: `int(x)` `long(x)` `real(x)` `byte(x)` ... ; `int("12")` parses (fallible). Integers wrap. `7 / 2 = 3`.
Truthy: number != 0, non-empty str/slice, non-nil pointer.

## Operators (loosest to tightest)

`else` | `a if c else b` | `or` | `and` | `not` | `== != < <= > >= in` | `\|` | `^` | `&` | `<< >>` | `+ -` | `* / %` | unary `- * &` | `f() a[i] a.f x? a[i++]`

Assign: `= += -= *= /= %= |= &= ^= or=` | `x++` `x--` (statements).

## Strings

`"a{x}b"` `{x:.2}` | escapes `\n \t \r \0 \\ \" \' \{ \} \xHH` | `s[i]` byte | `s[a..b]` `s[..b]` `s[a..]` | `*s` = `s[0]` | `s + t` | `c in "abc"` | `buf []byte` + `buf.push(c)` + `str(buf)`.

## Control

```text
if c / elif c / else          while c          for                (forever)
for i in n                    for i in a..b    for v in xs        (v aliases)
for i, v in xs                for k in m       for k, v in m
match x                       break  continue  ret [v]   err ["msg"]
 pat: stmt
 else: stmt
```

## Functions

`fn add a, b` | `fn sq x = x * x` | `fn f a, b = 1` | `fn f(a int) int` | `fn f(a int) int!` | final expression returns | `ret v` | `print x` (statement calls drop parens) | `x.f(y)` = `f(x, y)`.
Wrap a paren-less argument in `()` when it starts with `-`, `*`, `&`, `[`, `(` after a name, or a type name: `print(-x)`.

## Collections

`xs = [1, 2]` | `ys []int` | `new [n]T` | `xs.push(v)` | `xs[a..b]` | `[e for x in it]` | `sort(xs)` `sort(xs, cmp)` `sorted(xs)`
`m map[str]int` | `m[k] = v` `m[k] += 1` | `k in m` | `m.len` | `map[str]int{"a": 1}`
`s.split(sep)` (`""` = whitespace) | `join` | `lines` | `trim` | `lower` | `upper(bytes)`

## Types and sums

`type P` + fields `x int`, `y int = 0` | `P{x: 1}` | `new P` | `new P in a`
`type T = A int | B str | C` | `A(1)` `C()` | `match t` + `A n: ...` `C: ...`

## Errors, memory, modules, FFI

`T!` result | `f()?` propagate | `f() else v` / `else ret` / `else break` / `else continue` / `else err` | `xs[i] else d` (catches out of bounds) | multi-line `else` block must end with `ret`/`err`/`break`/`continue`
`scope` / `scope a` + `new T in a` | `finally stmt` | M1: scoped values cannot escape
`use mod` `use dir/mod` | `_private` | `-I dir` | module = definitions only
`extern "C"` / `extern "C" "m"` + indented `fn name(x real) real`

## Prelude

`print read write close args listen accept recv send int long uint ulong byte real str digit alpha word lower upper trim lines split join push sort sorted len swap`

## A verified tour

```ark
type Pt
 x int
 y int = 0

type Cmd = Go int | Stop

fn dist p Pt = p.x * p.x + p.y * p.y
fn half(n int) int!
 if n % 2 err
 n / 2

fn run c Cmd
 match c
  Go n: print "go {n}"
  Stop: print "stop"

p = Pt{x: 3, y: 4}
print dist(p)
xs = [i * 2 for i in 1..4]
m map[str]int
for w in "b a b".split("") m[w] += 1
for k, v in m print "{k}:{v}"
print half(8) else -1
print half(7) else -1
v = xs[9] else 0
run(Go(2))
run(Stop())
print "{xs.len} {v} {3 in 1..5}"
```

```output
25
b:2
a:1
4
-1
go 2
stop
3 0 true
```

---

Previous: [Chapter 15](15_idioms_and_patterns.md) | Next: [Chapter 17: ark for C, Rust and Python users](17_ark_for_C_Rust_Python_users.md) | [Contents](README.md)
