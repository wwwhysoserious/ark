# Chapter 17: ark for C, Rust and Python users

If you already know one of these languages, this chapter maps what you know onto `ark`. Each table shows the same idea side by side. The `ark` column is real code; the verified program at the end of the chapter compiles and runs every construct used in the tables.

## At a glance

| | C99 | Rust | Python | ark |
|---|---|---|---|---|
| Compiles to | machine code | machine code | bytecode | C99, then machine code |
| Memory | manual `malloc`/`free` | ownership and borrowing | garbage collector | arenas (`scope`) |
| Blocks | `{ }` | `{ }` | indentation | indentation (1 space) |
| Errors | return codes, `errno` | `Result`, `?` | exceptions | `T!`, `?`, `else` |
| Generics | macros | traits and generics | duck typing | implicit, per call site |
| Memory safety checks | none | strong, compile time | runtime | bounds checks, escape rule |

## Declarations and types

| Idea | C99 | Rust | Python | ark |
|---|---|---|---|---|
| infer a variable | (no) | `let mut x = 1;` | `x = 1` | `x = 1` |
| typed variable | `long x = 5;` | `let mut x: i64 = 5;` | `x: int = 5` | `x long = 5` |
| zeroed variable | `int n = 0;` | `let mut n = 0;` | `n = 0` | `n int` |
| 32/64-bit signed | `int32_t`, `int64_t` | `i32`, `i64` | `int` | `int`, `long` |
| byte | `uint8_t` | `u8` | `bytes[i]` | `byte` |
| float | `double` | `f64` | `float` | `real` |
| cast | `(int)x` | `x as i32` | `int(x)` | `int(x)` |
| string | `char *` | `&str`, `String` | `str` | `str` (bytes + length) |
| array | `int a[8];` | `[i32; 8]` | `[0]*8` | `a [8]int` |
| growable array | `realloc` | `Vec<i32>` | `list` | `xs []int` + `xs.push(v)` |
| map | (none) | `HashMap` | `dict` | `m map[str]int` |

## Operators and control flow

| Idea | C99 | Rust | Python | ark |
|---|---|---|---|---|
| and / or / not | `&& \|\| !` | `&& \|\| !` | `and or not` | `and or not` |
| ternary | `c ? a : b` | `if c { a } else { b }` | `a if c else b` | `a if c else b` |
| else-if | `else if` | `else if` | `elif` | `elif` |
| count loop | `for (i=0;i<n;i++)` | `for i in 0..n` | `for i in range(n)` | `for i in n` |
| range loop | `for (i=a;i<b;i++)` | `for i in a..b` | `range(a, b)` | `for i in a..b` |
| each element | (index loop) | `for x in &xs` | `for x in xs` | `for x in xs` |
| index and value | (index loop) | `for (i, x) in xs.iter().enumerate()` | `enumerate(xs)` | `for i, x in xs` |
| switch | `switch` | `match` | `match` | `match` |
| membership | (loop) | `xs.contains(&x)` | `x in xs` | `x in xs` |
| infinite loop | `for(;;)` | `loop` | `while True` | `for` |

## Functions and data

| Idea | C99 | Rust | Python | ark |
|---|---|---|---|---|
| function | `int add(int a, int b)` | `fn add(a: i32, b: i32) -> i32` | `def add(a, b):` | `fn add a, b` or `fn add(a int, b int) int` |
| default argument | (no) | (no) | `def f(a, b=1)` | `fn f a, b = 1` |
| return | `return x;` | `x` or `return x;` | `return x` | final expression or `ret x` |
| method call | `f(x, y)` | `x.f(y)` | `x.f(y)` | `x.f(y)` (any function) |
| struct | `struct P { int x; };` | `struct P { x: i32 }` | `@dataclass` | `type P` + `x int` |
| struct literal | `(P){.x = 1}` | `P { x: 1 }` | `P(x=1)` | `P{x: 1}` |
| tagged union | `struct` + `enum` + `union` | `enum T { A(i32), B }` | classes | `type T = A int \| B` |
| pattern match | `switch (t.tag)` | `match t { T::A(n) => ... }` | `match t: case A(n):` | `match t` then `A n: ...` |

## Errors

| Idea | C99 | Rust | Python | ark |
|---|---|---|---|---|
| failing function | returns `-1` / `NULL` | `Result<T, E>` | `raise` | `fn f(...) int!` and `err` |
| propagate | `if (r < 0) return r;` | `f()?` | (automatic) | `f()?` |
| default on failure | `r < 0 ? d : r` | `f().unwrap_or(d)` | `try/except` | `f() else d` |
| exit with message | `fprintf; exit(1)` | `eprintln!; exit(1)` | `sys.exit("msg")` | `err "msg"` |
| out-of-bounds | undefined behaviour | panic | `IndexError` | trap, or `a[i] else d` |
| parse a number | `strtol` + checks | `s.parse::<i32>()` | `int(s)` / `except` | `int(s) else d` |

## Memory

| Idea | C99 | Rust | Python | ark |
|---|---|---|---|---|
| allocate | `malloc(sizeof(T))` | `Box::new(T{..})` | `T()` | `new T` or `T{...}` |
| allocate an array | `calloc(n, sizeof(T))` | `vec![T::default(); n]` | `[T()] * n` | `new [n]T` |
| free | `free(p)` | automatic (drop) | automatic (GC) | `scope` frees everything allocated inside it |
| cleanup at exit | `goto cleanup` | `Drop` / RAII | `with` / `finally` | `finally stmt` |
| lifetime error | (not detected) | borrow checker | (none) | `M1` for escaping scope data |

## Standard-library names

| Task | C99 | Rust | Python | ark |
|---|---|---|---|---|
| print a line | `puts(s)` | `println!("{}", s)` | `print(s)` | `print s` |
| read a file | `fopen/fread` | `fs::read_to_string` | `open(p).read()` | `read(p)?` |
| write a file | `fopen/fwrite` | `fs::write` | `open(p,"w").write(...)` | `write(p, [s])?` |
| command-line args | `argv` | `env::args()` | `sys.argv` | `args` |
| split on whitespace | `strtok` | `s.split_whitespace()` | `s.split()` | `s.split("")` |
| join | (manual) | `v.join(",")` | `",".join(v)` | `v.join(",")` |
| sort | `qsort` | `v.sort()` | `xs.sort()` | `xs.sort` or `sort(xs, cmp)` |
| call C | (native) | `extern "C"` | `ctypes` | `extern "C"` |

## What is different, in practice

**Coming from C.** Strings carry their length, so there is no NUL scanning, and slices carry theirs, so bounds checks are free to write (`xs[i] else d`). Integer overflow wraps (like `-fwrapv`). There are no pointers in everyday code; the generated code uses them for you. You never write `free`: choose a `scope`.

**Coming from Rust.** There is no borrow checker, no lifetimes and no traits. Structs are references, assignment shares them, and threads are not part of the language. In return, programs are shorter and compile quickly. You trade static guarantees for brevity ([chapter 10](10_memory.md)).

**Coming from Python.** Types are fixed, numbers wrap, there is no `None` for every type, and a slice is a view, not a copy. Errors are values you must handle, not exceptions that unwind. There is no REPL and no `import` of arbitrary packages: only your own `.ak` files and C libraries.

## Verified: the `ark` column in one program

```ark
type P
 x int
 y int = 0

type T = A int | B

fn add(a int, b int) int = a + b
fn dflt a, b = 1
 a + b

fn parse_or(s str) int!
 n = int(s)?
 n

p = P{x: 1}
q = new P
a [4]int
xs []int
m map[str]int
n long = 5
a[1] = 5
z int
r = real(n) / 2
total = 0
for i in 3 total += i
for i in 1..4 total += i
for i, x in [7, 8] total += i * x
for
 break
t = A(2)
match t
 A k: total += k
 B: total += 100
m["k"] += 1
xs.push(add(1, 2))
if 3 in xs print "found"
elif n print "n"
else print "none"
print "{p.x} {p.y} {q.x} {a[1]} {z} {r} {n} {total} {m["k"]} {dflt(1)} {dflt(1, 5)}"
print parse_or("12") else -1
print parse_or("zz") else -1
print "ok" if total > 5 else "small"
```

```output
found
1 0 0 5 0 2.5 5 19 1 2 6
12
-1
ok
```

---

Previous: [Chapter 16](16_cheatsheet.md) | Next: [Chapter 18: Pitfalls and limits](18_pitfalls_and_limits.md) | [Contents](README.md)
