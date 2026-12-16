# Chapter 4: Operators

This chapter lists every operator, from loosest to tightest binding, and the assignment forms. `ark` uses words (`and`, `or`, `not`) for logic and has no `&&`, `||` or `!`.

## Precedence table

Loosest first. Operators on one row bind equally and associate to the left.

| Level | Operators | Notes |
|---|---|---|
| 1 | `else` | error / absence fallback: `f() else 0` ([chapter 9](09_errors.md)) |
| 2 | `a if c else b` | ternary |
| 3 | `or` | short-circuit |
| 4 | `and` | short-circuit |
| 5 | `not` | prefix |
| 6 | `==` `!=` `<` `<=` `>` `>=` `in` | **no chaining**: one comparison per expression |
| 7 | `\|` | bitwise or |
| 8 | `^` | bitwise xor |
| 9 | `&` | bitwise and |
| 10 | `<<` `>>` | shifts |
| 11 | `+` `-` | |
| 12 | `*` `/` `%` | |
| 13 | unary `-` `*` `&` | negate, dereference / first element, address-of |
| 14 | `f(x)` `a[i]` `a.f` `x?` `a[i++]` | postfix |

The bitwise operators bind tighter than comparison (as in Rust, unlike C), so `x & 1 == 0` means `(x & 1) == 0`.

## Arithmetic

`+ - * / %` work on any numeric type. Integer `/` truncates toward zero and `%` has the sign of the left operand; mixing an integer with a `real` gives a `real`. `+` also concatenates strings ([chapter 3](03_strings_and_text.md)).

```ark
print 7 + 3 * 2
print (7 + 3) * 2
print 7 / 2
print 7 % 4
print 7.0 / 2
print 2 + 3 * 4 - 1
```

```output
13
20
3
3
3.5
13
```

A constant division by zero is rejected at compile time (`E10`); a division by zero at run time is not checked and crashes the process, as in C.

```ark-error
print 1 / 0
```

```error
E10@1:11 division by zero
```

Applying an operator to the wrong types is also `E10`:

```ark-error
print "a" - 1
```

```error
E10@1:11 bad operands str - int
```

## Bitwise operators and shifts

```ark
a = 12
b = 10
print a & b
print a | b
print a ^ b
print 1 << 4
print 256 >> 2
print a & 4 == 4
```

```output
8
14
6
16
64
true
```

Shifting by the width of the type or more is undefined, as in C.

## Comparison and `in`

Comparisons produce a `bool`. They cannot be chained: `1 < x < 10` is a syntax error. Combine two comparisons with `and`, or use `in` with a range.

```ark
x = 5
print x > 3
print x != 5
print x >= 1 and x <= 10
print x in 1..10
print x in 6..10
```

```output
true
false
true
true
false
```

`in` also tests membership in a string (a byte occurs in it) and in a slice or array:

```ark
c = 'e'
print c in "aeiou"
xs = [10, 20, 30]
print 20 in xs
print 25 in xs
```

```output
true
true
false
```

A range `a..b` is half-open: `1..10` contains 1 through 9. Ranges are used in `for` loops, in slicing, and with `in`; they are not stored in variables.

## Logic: `and`, `or`, `not`

`and` and `or` short-circuit: the right operand is evaluated only when needed. Operands may be any truthy value ([chapter 2](02_types_and_variables.md)); the result is a `bool`.

```ark
fn loud x
 print "evaluated {x}"
 ret x
print loud(0) and loud(1)
print loud(1) or loud(2)
print not 0
print not "text"
```

```output
evaluated 0
false
evaluated 1
true
true
false
```

Precedence: `not` first, then `and`, then `or`. So `a or b and c` is `a or (b and c)`.

```ark
print true or false and false
print (true or false) and false
```

```output
true
false
```

## The ternary expression

`a if cond else b` evaluates `cond` first and then only the chosen branch. It can be nested to the right.

```ark
n = 7
print "odd" if n % 2 else "even"
grade = "A" if n > 8 else "B" if n > 5 else "C"
print grade
```

```output
odd
B
```

## Assignment forms

| Form | Meaning |
|---|---|
| `x = e` | declare or assign |
| `a, b = e1, e2` | parallel assignment (swap with `a, b = b, a`) |
| `x += e` `-=` `*=` `/=` `%=` | arithmetic update |
| `x \|= e` `&=` `^=` | bitwise update |
| `x or= e` | assign `e` only if `x` is falsy |
| `x++` `x--` | add or subtract one (statements, not expressions) |

```ark
x = 10
x += 5
x -= 3
x *= 2
x /= 4
x %= 4
print x
bits = 0
bits |= 5
bits &= 4
bits ^= 1
print bits
name = ""
name or= "default"
name or= "ignored"
print name
a, b = 1, 2
a, b = b, a
print "{a} {b}"
n = 0
n++
n++
n--
print n
```

```output
2
5
default
2 1
1
```

`x++` and `x--` are statements. They cannot be used inside a larger expression, with one exception: inside an index brackets, `a[i++]` reads `a[i]` and then increments `i`.

```ark
src = [10, 20, 30]
i = 0
a = src[i++]
b = src[i++]
print "{a} {b} {i}"
```

```output
10 20 2
```

Using `++` in a larger expression is a syntax error:

```ark-error
n = 0
m = n++ + 1
```

```error
S4@2:6 want end of line got '++'
```

## Unary operators

`-x` negates. `*s` on a string or slice is its first element (`s[0]`), bounds-checked. `&x` takes the address of a variable, and `*p` on a pointer reads what it points to ([chapter 10](10_memory.md)).

```ark
v = 5
print(-v)
print(*"hey")
p = &v
*p = 9
print v
```

```output
-5
104
9
```

## Common mistakes

> **Common mistakes**
>
> - **Writing `&&`, `||` or `!`.** Use `and`, `or`, `not`. The symbols are not operators and give confusing errors (`!x` is `S4`, `a && b` parses as `a & &b` and gives `E13`).
> - **Chaining comparisons.** `1 < x < 10` is an `S4` syntax error; write `x in 1..10`.
> - **Assuming C precedence for `&` and `==`.** In `ark` the bitwise operators bind tighter than `==`.
> - **Using `x++` as a value.** `y = x++` is a syntax error; only `a[i++]` is allowed.
> - **Starting a paren-less call argument with `-`, `*` or `&`.** `print -x` is a subtraction; write `print(-x)`.
> - **Dividing integers and expecting a fraction.** `1 / 2` is `0`.

## Exercises

1. Print whether 2024 is a leap year (divisible by 4 and not by 100, or divisible by 400).
2. Print the larger of two variables `a` and `b` using a ternary.
3. Swap two variables and then add 1 to the first one, using only `,` assignment and `+=`.

<details>
<summary>Solutions</summary>

**1.**

```ark
y = 2024
print(y % 4 == 0 and y % 100 != 0 or y % 400 == 0)
```

```output
true
```

**2.**

```ark
a = 3
b = 8
print a if a > b else b
```

```output
8
```

**3.**

```ark
a, b = 1, 2
a, b = b, a
a += 1
print "{a} {b}"
```

```output
3 1
```

</details>

---

Previous: [Chapter 3](03_strings_and_text.md) | Next: [Chapter 5: Control flow](05_control_flow.md) | [Contents](README.md)
