# Chapter 2: Types and variables

`ark` is statically typed, but you rarely write a type: the first assignment to a name declares it and the compiler infers the type from the right-hand side. This chapter lists the types, the three ways to declare a variable, and the rules for conversions and wrapping.

## The built-in types

| Type | Meaning | C type |
|---|---|---|
| `int` | 32-bit signed integer | `int32_t` |
| `long` | 64-bit signed integer | `int64_t` |
| `uint` | 32-bit unsigned integer | `uint32_t` |
| `ulong` | 64-bit unsigned integer | `uint64_t` |
| `byte` | 8-bit unsigned integer | `uint8_t` |
| `real` | 64-bit floating point | `double` |
| `bool` | `true` or `false` | `bool` |
| `str` | immutable-by-convention byte string: pointer + length | `{p, n}` |

Composite types (`[]T`, `[N]T`, `map[K]V`, structs, sum types, `*T`) have their own chapters: [7](07_collections.md), [8](08_structs_and_sum_types.md) and [10](10_memory.md).

## Declaring by assignment (inference)

The first assignment to a name in a scope declares it. Every variable is mutable; there is no `let` and no `const`.

```ark
a = 42
b = 2.5
c = "text"
d = true
e = 'x'
print a
print b
print c
print d
print e
```

```output
42
2.5
text
true
120
```

The inferred types are `int`, `real`, `str`, `bool` and `byte`. A character literal such as `'x'` is a `byte`, so it prints as a number.

An integer literal is an `int` unless it needs more room; then it becomes a `long`. A trailing `u` makes it unsigned. A literal with a fraction or exponent is a `real`.

```ark
small = 7
big = 3000000000
unsigned = 7u
sci = 1.5e3
print small
print big
print unsigned
print sci
```

```output
7
3000000000
7
1500
```

You can declare several names at once with a tuple assignment. The right-hand sides are all evaluated before any name is assigned, so it is also the way to swap:

```ark
a, b = 1, 2
a, b = b, a
print "{a} {b}"
```

```output
2 1
```

## Zero declarations

A name followed by a type (and no value) is declared **zeroed**. Several names may share one type.

```ark
n, o int
r real
ok bool
name str
buf [4]byte
xs []int
buf[0] = 7
print "{n} {o} {r} {ok} [{name}] {buf[0]} {buf.len} {xs.len}"
```

```output
0 0 0 false [] 7 4 0
```

Zero means `0`, `0.0`, `false`, the empty string, an array of zero bytes, an empty slice. Zero declarations are how you start accumulators and buffers.

## Typed declarations with a value

Write the type between the name and `=` when inference would pick the wrong type:

```ark
x long = 5
y real = 1
z byte = 200
print x
print y
print z
```

```output
5
1
200
```

Here `5` would have been an `int`, but `x` is a `long`. Writing `1` for a `real` works because integers convert implicitly where the target type is known.

To declare a slice or a pointer variable that starts empty, use `nil`, but only with a type:

```ark
xs []int = nil
xs.push(1)
print xs.len
```

```output
1
```

An untyped `nil` has no type to infer:

```ark-error
x = nil
```

```error
E7@1:5 cannot infer type of nil
```

## Reassignment keeps the type

A variable never changes type. Assigning a value of another type is `E2`:

```ark-error
a = 1
a = "one"
```

```error
E2@2:5 want int got str
```

Integer types convert into each other on assignment (see the next section); everything else needs an explicit cast.

## Casts

A type name used like a function converts a value: `int(x)`, `long(x)`, `uint(x)`, `ulong(x)`, `byte(x)`, `real(x)`.

```ark
print(int(3.99))
print(int(-3.99))
print(real(7) / 2)
print(byte(300))
print(long(1) << 40)
```

```output
3
-3
3.5
44
1099511627776
```

Converting `real` to an integer type needs an explicit cast and truncates toward zero. Casting an integer to a smaller type keeps the low bits (`300` becomes `44`).

The same names parse text: `int("42")` returns an `int!`, a value that may be an error. See [chapter 9](09_errors.md) and [chapter 13](13_prelude_reference.md).

Implicit conversion happens only between integer types in assignments and arguments. A `real` is never converted to an integer silently:

```ark-error
n int = 3.5
```

```error
E2@1:9 want int got real
```

## Integer arithmetic wraps

Integers have fixed width and overflow **wraps around** like two's complement in C (the compiler passes `-fwrapv`). There is no overflow trap.

```ark
a int = 2147483647
a++
print a
b byte = 255
b++
print b
u uint = 0
u--
print u
```

```output
-2147483648
0
4294967295
```

Division of integers truncates toward zero, and `%` takes the sign of the left operand. To get a fractional result, convert one side to `real` first.

```ark
x = 7
y = 2
print x / y
print x % y
print(real(x) / y)
print(-7 / 2)
print(-7 % 2)
```

```output
3
1
3.5
-3
-1
```

> **Note.** A paren-less call such as `print x` needs the first argument to start with a literal or a name. `print -7 / 2` reads as a subtraction, and `print real(x)` fails because `real` is a type keyword. Wrap such arguments in parentheses: `print(-7 / 2)`, `print(real(x))`. See [chapter 6](06_functions.md).

## Truthiness

Conditions in `if`, `while`, `not`, `and` and `or` accept more than `bool`. A value is **true** when:

- a number is not zero;
- a `str` or slice has length greater than zero;
- a pointer or struct reference is not `nil`.

```ark
n = 0
s = ""
xs = [1]
if n print "n true"
else print "n false"
if s print "s true"
else print "s false"
if xs print "xs true"
else print "xs false"
if not s print "empty string is falsy"
```

```output
n false
s false
xs true
empty string is falsy
```

A comparison such as `a == b` is a `bool`; arithmetic results are numbers and can be tested directly (`if n % 2` means "n is odd").

## Scope

A variable lives in the block where it is first assigned and disappears when the block ends. Top-level variables are visible to functions defined **below** them, and assigning to such a name inside a function updates the global rather than declaring a local. A name that does not exist yet is always a new local of the innermost block.

```ark
count = 0
fn setit
 count = 5
fn local
 tmp = 9
 print tmp
setit()
local()
print count
```

```output
9
5
```

Using a name outside its block is `E1`:

```ark-error
if true
 inner = 3
print inner
```

```error
E1@3:7 undefined inner
```

## Common mistakes

> **Common mistakes**
>
> - **Using `1/2` and expecting `0.5`.** Integer division truncates: `1 / 2` is `0`. Write `1.0 / 2` or `real(a) / b`.
> - **Forgetting wraparound.** `byte` and `int` wrap silently. Use `long` or `ulong` for large counters.
> - **`x = nil` with no type.** Declare it as `xs []int = nil`.
> - **Assigning a `real` to an `int`.** Use `int(x)`; the compiler will not truncate for you (`E2`).
> - **Expecting a `char` type.** `'a'` is a `byte`; `print 'a'` prints `97`. Chapter 3 shows how to print characters.
> - **Changing a variable's type.** `a = 1` then `a = "one"` is `E2`.

## Exercises

1. Declare `total` as a `long` set to 5000000000 and print it plus one.
2. Print the integer average of 7 and 2, and the exact (real) average.
3. What does this print: `b byte = 250` followed by a loop that does `b += 3` twice, then `print b`? Verify your answer.

<details>
<summary>Solutions</summary>

**1.**

```ark
total long = 5000000000
print total + 1
```

```output
5000000001
```

**2.**

```ark
print((7 + 2) / 2)
print(real(7 + 2) / 2)
```

```output
4
4.5
```

**3.**

```ark
b byte = 250
b += 3
b += 3
print b
```

```output
0
```

`250 + 3 = 253` and `253 + 3 = 256`, which does not fit in a byte and wraps to `0`.

</details>

---

Previous: [Chapter 1](01_hello_and_layout.md) | Next: [Chapter 3: Strings and text](03_strings_and_text.md) | [Contents](README.md)
