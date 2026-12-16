# Chapter 9: Errors

`ark` has no exceptions. A function that can fail says so in its return type (`T!`), and the caller must either propagate the failure with `?` or handle it with `else`. The compiler refuses to let a failure go unnoticed.

An *error value* is just a small integer code plus an optional message that was already printed. There is no error object to inspect; the only questions you can ask are "did it fail?" and "what do I do about it?".

## Fallible functions: `T!`

A function is **fallible** when its body can `err` or when it propagates a failure with `?`. For an untyped function the compiler infers this; for a typed signature write `!` after the return type.

```ark
fn half(n int) int!
 if n % 2 err "odd number"
 n / 2

print half(10) else -1
print half(7) else -1
```

```output
5
-1
```

`err` alone fails with code 1. `err "message"` first prints the message to standard error, then fails.

Calling a fallible function and ignoring the result is a compile error (`E8`):

```ark-error
fn half(n int) int!
 if n % 2 err
 n / 2
x = half(4)
```

```error
E8@4:5 unhandled error: use ? or else
```

## Handling with `else`

`expr else fallback` evaluates `expr`; if it failed, the fallback is used instead. The fallback can be a value, or one of the control statements `ret`, `break`, `continue`, `err`.

```ark
fn half(n int) int!
 if n % 2 err
 n / 2

a = half(8) else 0
b = half(9) else 0
print "{a} {b}"

for i in 4
 v = half(i) else continue
 print "half of {i} is {v}"
```

```output
4 0
half of 0 is 0
half of 2 is 1
```

In a function, `else ret` returns from the function when the call fails, and `else err "msg"` turns one failure into another:

```ark
fn half(n int) int!
 if n % 2 err
 n / 2

fn quarter(n int) int!
 h = half(n) else err "not divisible by two"
 half(h)?

print quarter(12) else -1
print quarter(6) else -1
```

```output
3
-1
```

### Handlers with several statements

When the fallback needs more than one statement, put `else` at the end of the line and indent a block under it. The block **must end by leaving**: `ret`, `err`, `break` or `continue`.

```ark
fn half(n int) int!
 if n % 2 err
 n / 2

for i in 1..4
 v = half(i) else
  print "skipping {i}"
  continue
 print "ok {v}"
```

```output
skipping 1
ok 1
skipping 3
```

A block that falls through is a syntax error:

```ark-error
fn half(n int) int!
 if n % 2 err
 n / 2
v = half(3) else
 print "oops"
```

```error
S4@4:13 else block expression must exit (ret/err/break/continue)
```

## Propagating with `?`

`f(x)?` unwraps a successful result, and on failure makes **the enclosing function fail with the same code**. It is the equivalent of "return the error to my caller".

```ark
fn half(n int) int!
 if n % 2 err
 n / 2

fn eighth(n int) int!
 a = half(n)?
 b = half(a)?
 half(b)?

print eighth(24) else -1
print eighth(12) else -1
```

```output
3
-1
```

`?` on something that cannot fail is `E9`; `else` on something that cannot fail or trap is `E16`:

```ark-error
x = 5
y = x?
```

```error
E9@2:6 ? needs a fallible call
```

```ark-error
x = 5 else 3
```

```error
E16@1:7 else has nothing to catch
```

## Errors at top level

The entry file's top-level statements are an implicit fallible `main`, so `?` and `err` work there too. An error that reaches the top ends the program with exit status 1. Messages given to `err` are printed to standard error; a bare failure (such as a failed `read`) prints nothing.

```ark
# exit: 1
print "start"
v = int("zz")?
print "never printed"
```

```output
start
```

```ark
# exit: 1
if args.len < 2 err "usage: prog <file>"
print "have an argument"
```

```stderr
usage: prog <file>
```

Use `ret N` at top level for a chosen exit status ([chapter 1](01_hello_and_layout.md)).

## Parsing text safely

The parsing functions `int(s)`, `long(s)`, `real(s)` and friends are fallible: they fail on any text that is not a complete number. That makes them the most common source of errors in real programs.

```ark
for s in ["42", " 7 ", "x1", ""]
 n = int(s.trim) else -1
 print "{s}: {n}"
```

```output
42: 42
 7 : 7
x1: -1
: -1
```

## Out-of-bounds accesses

Indexing `a[i]`, slicing `a[a..b]`, taking `*s` of an empty string, and indexing strings are bounds-checked. A violation normally **traps**: the program prints `index out of bounds` to standard error and aborts (status 134, `SIGABRT`).

```ark
# exit: 134
xs = [1, 2, 3]
i = 5
print xs[i]
```

```stderr
index out of bounds
```

Append `else` to turn the trap into a fallback value, a `ret`, or a block. This is the only way a failed bounds check can be caught, and it works on index, slice and `*s` expressions:

```ark
# exit: 2
xs = [1, 2, 3]
i = 5
print xs[i] else -1
part = xs[1..9] else xs
print part.len
s = ""
c = (*s) else 0
print c
i = 7
v = xs[i] else
 print "index {i} out of range"
 ret 2
print "unreachable"
```

```output
-1
3
0
index 7 out of range
```

(Here `ret 2` ends the program with status 2 from the implicit main, so the last line is not printed. See the exit-status note in chapter 1.)

Constant indices that are provably wrong are caught at compile time instead: `B1` for an index and `B2` for a slice ([chapter 14](14_error_catalog.md)).

> **Token tip.** `x else d` replaces a four-line `if`/bounds check, which is why it matters for compact programs; it is also the single form for "default if parse fails".

## Compile-time diagnostics

Compiler errors are different from run-time errors: they are printed as one line, `CODE@LINE:COL message`, and the compiler exits with status 1. Chapter 14 lists every code with a failing program and the fix. A program can produce several diagnostics, one per line; fix the first, rebuild, and repeat.

## Common mistakes

> **Common mistakes**
>
> - **Ignoring a fallible call.** `x = int(s)` without `?` or `else` is `E8`.
> - **Using `?` in a function whose caller does not expect failure.** That is fine: `?` makes the enclosing function fallible. Calling it then requires `?` or `else`.
> - **A multi-line `else` block that does not leave.** The block must end with `ret`, `err`, `break` or `continue`.
> - **Using `else` after an assignment target.** `xs[i] = 3 else ...` is a syntax error; the `else` belongs to a read expression.
> - **Assuming `?` prints the failure.** Only `err "msg"` prints a message. A propagated failure is silent.
> - **Expecting a stack trace on traps.** An out-of-bounds trap prints one fixed line and aborts.

## Exercises

1. Write `fn safe_div(a int, b int) int!` that fails with `"divide by zero"` when `b` is 0, and print `safe_div(7, 2)` and `safe_div(1, 0)` with a fallback of `-1`.
2. Parse the strings `"10"`, `"abc"`, `"30"` and print their sum, skipping unparsable ones with `continue`.
3. Read element `i` of a 3-element slice for `i` in `0..5`, printing `none` when out of range.

<details>
<summary>Solutions</summary>

**1.**

```ark
fn safe_div(a int, b int) int!
 if b == 0 err "divide by zero"
 a / b
print safe_div(7, 2) else -1
print safe_div(1, 0) else -1
```

```output
3
-1
```

**2.**

```ark
total = 0
for s in ["10", "abc", "30"]
 n = int(s) else continue
 total += n
print total
```

```output
40
```

**3.**

```ark
xs = [5, 6, 7]
for i in 5
 v = xs[i] else
  print "none"
  continue
 print v
```

```output
5
6
7
none
none
```

</details>

---

Previous: [Chapter 8](08_structs_and_sum_types.md) | Next: [Chapter 10: Memory](10_memory.md) | [Contents](README.md)
