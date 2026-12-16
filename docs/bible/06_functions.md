# Chapter 6: Functions

A function is declared with `fn`. Parameter types, the return type and even the parentheses are optional: the compiler infers what you leave out. This chapter shows every declaration form, how values are returned, and the paren-less call syntax with its limits.

## Declaration forms

```ark
fn add a, b
 a + b

fn square x = x * x

fn greet name, punct = "!"
 print "hello {name}{punct}"

fn hello
 print "hello"

print add(2, 3)
print square(7)
greet("ark")
greet("ark", "?")
hello()
```

```output
5
49
hello ark!
hello ark?
hello
```

| Form | Meaning |
|---|---|
| `fn add a, b` + block | untyped parameters, block body |
| `fn square x = x * x` | one-expression body after `=` |
| `fn greet name, punct = "!"` | `punct` has a default value |
| `fn hello` | no parameters |
| `fn parse(s str) int!` | typed signature with parentheses |

Parameters without a type are **implicit generics**: the compiler generates one copy of the function per combination of argument types it sees (monomorphisation). `add(1, 2)` and `add(1.5, 2.5)` are two different compiled functions, and `add("a", "b")` works too because `+` is defined for strings.

```ark
fn add a, b = a + b
print add(1, 2)
print add(1.5, 2.25)
print add("ab", "cd")
```

```output
3
3.75
abcd
```

## Typed signatures

Write the parameter types in parentheses, then the return type directly after the closing parenthesis. There must be **no space** between the name and `(` in a declaration.

```ark
fn area(w int, h int) int
 w * h

fn mean(xs []real) real
 total = 0.0
 for x in xs total += x
 total / real(xs.len)

print area(3, 4)
print mean([1.0, 2.0, 6.0])
```

```output
12
3
```

Several adjacent parameters may share one type only by repeating it: `fn f(a int, b int)`. A trailing `!` on the return type marks a fallible function (`int!` is "an `int` or an error"); see [chapter 9](09_errors.md).

Untyped and typed styles can be mixed within a program; use types where they make an interface clear (public module functions, FFI) and leave them off in small helpers.

A missing or wrong type shows up at the call site:

```ark-error
fn area(w int, h int) int = w * h
print area("a", 2)
```

```error
E2@2:12 want int got str
```

## Returning values

A function returns the value of its **final expression**. Use `ret value` for an early return. `ret` with no value leaves a function that returns nothing.

```ark
fn sign n
 if n < 0 ret -1
 if n > 0 ret 1
 0

fn show n
 if n < 0
  print "negative"
  ret
 print "non-negative"

print sign(-5)
print sign(0)
show(-1)
show(1)
```

```output
-1
0
negative
non-negative
```

`ret` takes exactly one value; there are no multiple return values. Return a struct ([chapter 8](08_structs_and_sum_types.md)) or write results into a slice parameter.

An `if`/`else` is a statement, not an expression, so it never provides the final value of a function. Use `ret` inside the branches, or the ternary operator:

```ark
fn pick c
 if c ret "yes"
 else ret "no"
print pick(true)
print pick(false)

fn pick2 c = "yes" if c else "no"
print pick2(true)
```

```output
yes
no
yes
```

Returning the wrong shape is `E11`:

```ark-error
fn f(n int) int
 ret
print f(1)
```

```error
E11@2:2 ret needs a value of type int
```

## Calling without parentheses

A call used as a **statement** may drop its parentheses and commas stay as separators. `print x` is the most common example.

```ark
fn swap2 a, b
 print "{b} {a}"
swap2 1, 2
print "done"
```

```output
2 1
done
```

The rules:

- Only statements can omit parentheses. In an expression you must write `f(x)`.
- A call with no arguments always needs `()`.
- The first argument must start with a literal or a name. If it starts with a `(`-less operator (`-x`, `*p`, `&v`), or with a type name (`int`, `real`, `str`, ...), wrap the whole argument list in parentheses.

```ark
x = 5
print(-x)
print(real(x) / 2)
print(str(x) + "!")
```

```output
-5
2.5
5!
```

A type word where a paren-less argument is expected is a syntax error (`S4`):

```ark-error
x = 5
print real(x)
```

```error
S4@2:11 want end of line got '('
```

## Methods are just functions (UFCS)

`x.f(y)` means `f(x, y)` and `x.f` means `f(x)`. This is how `s.trim.lower.split("")` chains work. It applies to **every** function, including your own, and to the prelude.

```ark
fn double x = x * 2
fn clamp x, lo, hi
 if x < lo ret lo
 if x > hi ret hi
 x

print 21.double
print 15.clamp(0, 10)
print "  Mixed Case  ".trim.lower
```

```output
42
10
mixed case
```

The same call with an unknown name is `E6` ("no field or method"):

```ark-error
x = 1
print x.nothing
```

```error
E6@2:9 int has no nothing
```

## Recursion and ordering

Functions can call themselves and each other. Declaration order does not matter for functions, but a function can only see top-level **variables** declared above it ([chapter 1](01_hello_and_layout.md)).

```ark
fn fib n
 if n < 2 ret n
 fib(n - 1) + fib(n - 2)

fn is_even n = n == 0 or is_odd(n - 1)
fn is_odd n = n != 0 and is_even(n - 1)

print fib(20)
print is_even(10)
```

```output
6765
true
```

## Passing values

Numbers, `bool`, `str` and slices are passed by value (a slice is a pointer plus a length, so the elements are shared). Structs declared with `type` are passed as references to their data, so a function can modify the caller's struct. [Chapter 8](08_structs_and_sum_types.md) has the details. The built-in `swap(a, b)` exchanges two places:

```ark
fn bump xs
 xs[0] += 100
nums = [1, 2, 3]
bump(nums)
print nums[0]
a, b = 1, 2
swap(a, b)
print "{a} {b}"
```

```output
101
2 1
```

## Common mistakes

> **Common mistakes**
>
> - **A space before `(` in a declaration.** `fn area (w int) int` is an `S4` syntax error. Write `fn area(w int) int`.
> - **Using `if`/`else` as the last line to produce a value.** It yields nothing; use `ret` or a ternary.
> - **Calling a zero-argument function without `()`.** `hello` alone is a reference to the function (`E5`); write `hello()`.
> - **Starting a paren-less argument with `-`, `*`, `&` or a type name.** Use `print(-x)`.
> - **Returning two values.** Only one value per `ret`. Return a struct.
> - **Expecting an unused generic function to be checked.** A function that nothing calls is never compiled, so its body errors are not reported until it is used.

## Exercises

1. Write `fn max2 a, b` that returns the larger value and prints `max2(3, 9)` and `max2(2.5, 1.5)`.
2. Write a typed `fn gcd(a int, b int) int` using recursion and print `gcd(48, 18)`.
3. Define `fn inc x = x + 1`, then print `5.inc.inc` to show chained UFCS.

<details>
<summary>Solutions</summary>

**1.**

```ark
fn max2 a, b = a if a > b else b
print max2(3, 9)
print max2(2.5, 1.5)
```

```output
9
2.5
```

**2.**

```ark
fn gcd(a int, b int) int
 if b == 0 ret a
 gcd(b, a % b)
print gcd(48, 18)
```

```output
6
```

**3.**

```ark
fn inc x = x + 1
print 5.inc.inc
```

```output
7
```

</details>

---

Previous: [Chapter 5](05_control_flow.md) | Next: [Chapter 7: Collections](07_collections.md) | [Contents](README.md)
