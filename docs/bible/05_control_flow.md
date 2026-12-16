# Chapter 5: Control flow

`ark` has four control constructs: `if`, `while`, `for` and `match`, plus `break` and `continue`. Conditions take no parentheses and no colon; the body is an indented block or a single statement on the same line.

## `if`, `elif`, `else`

```ark
n = 15
if n % 15 == 0
 print "fizzbuzz"
elif n % 5 == 0
 print "buzz"
elif n % 3 == 0
 print "fizz"
else
 print n
```

```output
fizzbuzz
```

There is no `else if` (two words); the keyword is `elif`.

```ark-error
n = 1
if n == 1
 print "one"
else if n == 2
 print "two"
```

```error
S4@4:6 want expression got 'if'
```

When the body is a single simple statement it can follow the condition on the same line, and `else` goes on the next line:

```ark
n = 4
if n > 3 print "big"
else print "small"
```

```output
big
```

### Declaring inside the condition

A condition may be an assignment. The value is stored and then tested for truthiness, which makes it a compact way to test a result:

```ark
fn find_first xs, want
 for i, v in xs
  if v == want ret i + 1
 ret 0
if pos = find_first([5, 6, 7], 6) print "found at {pos}"
```

```output
found at 2
```

## `while`

`while cond` repeats while the condition is truthy.

```ark
n = 1
while n < 100
 n *= 2
print n
```

```output
128
```

## `for`

All loops except `while` use `for`. The forms:

| Form | Iterates |
|---|---|
| `for` | forever (leave with `break` or `ret`) |
| `for i in n` | `i` from `0` to `n - 1` (`n` is an integer) |
| `for i in a..b` | `i` from `a` to `b - 1` |
| `for v in xs` | each element of a slice, array, or string (bytes) |
| `for i, v in xs` | index and element |
| `for k in m` | the keys of a map, in insertion order |
| `for k, v in m` | key and value of a map |

```ark
for i in 3 print i
for i in 5..8 print i
for v in [10, 20] print v
for i, v in "ab" print "{i}:{v}"
```

```output
0
1
2
5
6
7
10
20
0:97
1:98
```

An infinite loop with an explicit exit:

```ark
n = 0
for
 n++
 if n == 3 break
print n
```

```output
3
```

The range `a..b` is half-open, and the bounds are evaluated once. If `a >= b` the loop body does not run.

```ark
for i in 5..5 print "never"
for i in 3..1 print "never"
print "done"
```

```output
done
```

### Loop variables are aliases

The loop variable of `for v in xs` is not a copy: it refers to the element itself. Assigning to it changes the slice. Use this for in-place updates, and iterate with `for i in xs.len` when you prefer explicit indexing.

```ark
xs = [1, 2, 3]
for v in xs
 v *= 10
print xs[0]
print xs[2]
for i in xs.len
 xs[i] += 1
print xs[0]
```

```output
10
30
11
```

### Iterating maps

Maps keep **insertion order**:

```ark
m map[str]int
m["b"] = 2
m["a"] = 1
for k in m print k
for k, v in m print "{k}={v}"
```

```output
b
a
b=2
a=1
```

## `break` and `continue`

`break` leaves the innermost loop. `continue` skips to its next iteration. Outside a loop either is `E14`.

```ark
for i in 10
 if i % 2 continue
 if i > 6 break
 print i
```

```output
0
2
4
6
```

```ark-error
break
```

```error
E14@1:1 break outside loop
```

## `match`

`match` compares one value with several patterns. Each arm is `pattern: statement` on one line. A match over numbers, strings or bytes should end with an `else:` arm (required when the `match` is used as an expression).

```ark
fn name_of n
 match n
  1: ret "one"
  2: ret "two"
  else: ret "many"
print name_of(2)
print name_of(9)
```

```output
two
many
```

Patterns are expressions, so strings and character literals work:

```ark
for c in "a+1"
 match c
  '+': print "plus"
  'a': print "letter a"
  else: print "other"
```

```output
letter a
plus
other
```

The compiler is lenient here: a *statement* `match` over numbers or strings with no `else:` compiles, and simply does nothing when no arm matches. Add `else:` anyway so that every case is deliberate.

### `match` as an expression

When every arm is an expression, `match` produces a value. An `else:` arm is required.

```ark
n = 2
word = match n
 1: "one"
 2: "two"
 else: "many"
print word
```

```output
two
```

Without the `else:` arm the compiler reports `E12`:

```ark-error
n = 3
x = match n
 1: 5
print x
```

```error
E12@2:5 match expression needs else
```

### Matching sum types

A sum type ([chapter 8](08_structs_and_sum_types.md)) is matched by variant name. A pattern of the form `Name x` binds the payload to `x`. If every variant is listed, no `else:` is needed; leaving one out is `E12`.

```ark
type Shape = Circle real | Rect int | Dot

fn describe s Shape
 match s
  Circle r: print "circle {r}"
  Rect w: print "rect {w}"
  Dot: print "dot"

describe(Circle(1.5))
describe(Rect(4))
describe(Dot())
```

```output
circle 1.5
rect 4
dot
```

```ark-error
type Shape = Circle real | Rect int | Dot

fn describe s Shape
 match s
  Circle r: print "circle {r}"
  Dot: print "dot"
describe(Dot())
```

```error
E12@4:2 match not exhaustive: missing Rect
```



## Common mistakes

> **Common mistakes**
>
> - **`else if`.** Use `elif`.
> - **Parentheses and colons.** `if (x > 1):` is not `ark`; write `if x > 1`.
> - **A multi-statement `match` arm.** An arm holds exactly one simple statement. Call a function, or `ret` / `break` / `continue`, for anything bigger.
> - **Forgetting `else:` on a `match` expression.** It is required (`E12`). On a statement `match` it is only good practice.
> > - **`break` in a `match` inside a loop.** It breaks the loop (a `match` is not a loop).

## Exercises

1. Print the numbers 1 to 20, replacing multiples of 3 with `fizz` (use `for`, `if`, `continue`).
2. Find the first power of two greater than 1000 using `while`, and print it.
3. Write `fn kind c` that returns `"digit"`, `"space"` or `"other"` for a byte using `match`, then classify `'7'`, `' '` and `'x'`.

<details>
<summary>Solutions</summary>

**1.**

```ark
for i in 1..21
 if i % 3 == 0
  print "fizz"
  continue
 print i
```

```output
1
2
fizz
4
5
fizz
7
8
fizz
10
11
fizz
13
14
fizz
16
17
fizz
19
20
```

**2.**

```ark
p = 1
while p <= 1000 p *= 2
print p
```

```output
1024
```

**3.**

```ark
fn kind c
 match c
  ' ': ret "space"
  '7': ret "digit"
  else: ret "other"
print kind('7')
print kind(' ')
print kind('x')
```

```output
digit
space
other
```

</details>

---

Previous: [Chapter 4](04_operators.md) | Next: [Chapter 6: Functions](06_functions.md) | [Contents](README.md)
