# Chapter 14: Error catalog

Every diagnostic is one line: `CODE@LINE:COL message`, written to standard error, and the compiler exits with status 1 (2 for an internal compiler error). This chapter lists **every** code with a minimal program that triggers it, the exact message the compiler prints, and how to fix it. Every example is checked by `verify_bible.py` against the real compiler.

When a file has several mistakes you get several lines, in order; fix the first one first, because later ones are often consequences of it. `ark check file.ak` reports diagnostics without building.

| Group | Codes |
|---|---|
| Lexical and syntax | [S1](#s1-invalid-character) [S2](#s2-unterminated-string-or-interpolation) [S3](#s3-indentation-error) [S4](#s4-syntax-error) [S5](#s5-invalid-escape-sequence) [S6](#s6-malformed-or-overflowing-number) |
| Semantic | E1 to E16 |
| Static bounds | B1, B2 |
| Memory | M1 |
| FFI | X1 |
| Modules | U1, U2, U3 |
| Driver | I1, C1, ICE |

## S1: Invalid character

The lexer met a character that is not part of the language: `;`, `@`, `$`, `` ` ``, `!` on its own and so on. Remember there is no statement terminator.

```ark-error
x = 1;
```

```error
S1@1:6 bad char ';'
```

**Fix:** Delete the character. Use `and`/`or`/`not` instead of `&&`/`||`/`!`.

## S2: Unterminated string or interpolation

A string literal reached the end of the line without its closing quote, or a `{` inside a string was never closed.

```ark-error
print "no end
```

```error
S2@1:7 unterminated string
```

```ark-error
print "value {1 + "
```

```error
S2@1:14 unterminated interpolation
```

**Fix:** Close the quote. To print a literal brace write `\{`.

## S3: Indentation error

Mixed tabs and spaces, an indent that is not a multiple of the established unit, a jump of more than one level, or an indented line with no header.

```ark-error
if true
 print "level 1"
   print "level 3"
```

```error
S3@3:1 indent jumps more than one level
```

**Fix:** Indent each block exactly one level deeper than its header, with a consistent unit and no tabs mixed with spaces. Other messages: `mixed tab/space indent`, `inconsistent indent`, `unexpected indent` (chapter 1).

## S4: Syntax error

The parser could not continue: a missing operand, a stray token, an unknown construct, an empty array literal `[]`, a comprehension with a filter, `++` inside an expression, a chained comparison, or an `else` block that does not leave.

```ark-error
print (
```

```error
S4@1:8 want expression got end of line
```

```ark-error
xs = []
```

```error
S4@1:6 empty array literal
```

```ark-error
x = 1
if x > 0 < 5 print x
```

```error
S4@2:10 want expression got '<'
```

**Fix:** Read the message: `want X got Y` says what the parser expected and what it found. Check the previous line for a missing operand, and use parentheses around paren-less call arguments that start with a type name or an operator.

## S5: Invalid escape sequence

A backslash in a string or character literal is followed by a character that is not an escape.

```ark-error
print "bad \q escape"
```

```error
S5@1:12 bad escape \q
```

**Fix:** Use one of `\n \t \r \0 \\ \" \' \{ \} \xHH`. To print a backslash write `\\`.

## S6: Malformed or overflowing number

A numeric literal is malformed, or too large for the widest integer type.

```ark-error
x = 99999999999999999999
```

```error
S6@1:5 number too large
```

**Fix:** Use a smaller value, or a `real` literal (`1e20`). Hexadecimal and binary literals do not exist in v0.2; write the decimal value.

## E1: Undefined name

A variable, function, type, variant or arena is used but was never declared (or is out of scope).

```ark-error
print y
```

```error
E1@1:7 undefined y
```

**Fix:** Declare the name before use, check the spelling, and remember that names declared inside an `if`, loop or `scope` block are not visible after it.

## E2: Type mismatch

A value of one type was used where another is required: assignment to a variable of another type, a wrong argument, a wrong return, a non-printable value in `print`.

```ark-error
x = 1
x = "a"
```

```error
E2@2:5 want int got str
```

```ark-error
type P
 x int
print P{}
```

```error
E2@3:7 cannot print P
```

**Fix:** Convert explicitly (`int(x)`, `str(x)`, `real(x)`) or change the declaration. The message `want T got U` names both types.

## E3: Wrong count

A call has the wrong number of arguments, an assignment has mismatched left and right sides, or a `for` has more than two loop variables.

```ark-error
fn f a, b = a
print f(1)
```

```error
E3@2:7 want 2 args got 1
```

**Fix:** Pass the right number of arguments (defaults make trailing ones optional) or fix the tuple assignment.

## E4: Duplicate declaration

The same function, type, variant, field or local is declared twice in one scope.

```ark-error
fn f = 1
fn f = 2
print f()
```

```error
E4@2:4 duplicate fn f
```

**Fix:** Rename one of them. Locals are redeclared by assignment, so this applies to `fn`, `type`, variants and fields.

## E5: Wrong kind of symbol

A value is called like a function, or a function is used like a value.

```ark-error
x = 1
x(2)
```

```error
E5@2:1 x is not a function
```

```ark-error
fn hello
 print 1
hello
```

```error
E5@3:1 hello is a function, call it
```

**Fix:** Call functions with `()`, and do not call variables.

## E6: Unknown field or method

A field access or UFCS call names something the type does not have.

```ark-error
type Point
 x int
p = Point{x: 1}
print p.z
```

```error
E6@4:9 Point has no field z
```

**Fix:** Check the field name and the struct definition; for a method, check that a function with that name takes this type as its first argument.

## E7: Cannot infer type

`nil` was assigned to a new variable without a type.

```ark-error
x = nil
```

```error
E7@1:5 cannot infer type of nil
```

**Fix:** Declare the type: `xs []int = nil`.

## E8: Unhandled error

A fallible (`T!`) call is used without `?` or `else`.

```ark-error
x = int("5")
```

```error
E8@1:5 unhandled error: use ? or else
```

**Fix:** Propagate with `?` (inside a fallible function or at top level) or provide a fallback with `else` (chapter 9).

## E9: `?` on a non-fallible expression

`?` was written after something that cannot fail.

```ark-error
x = 5
y = x?
```

```error
E9@2:6 ? needs a fallible call
```

**Fix:** Remove the `?`, or make the callee fallible.

## E10: Invalid operator or operands

An operator was applied to unsupported types, a condition is not truthy-able, or a constant division by zero was found.

```ark-error
print "a" - 1
```

```error
E10@1:11 bad operands str - int
```

```ark-error
print 1 / 0
```

```error
E10@1:11 division by zero
```

**Fix:** Convert the operands to compatible types, or avoid the constant zero divisor.

## E11: Invalid `ret`

`ret` without a value in a function that returns one, a value in a function that returns nothing, or more than one value.

```ark-error
fn f(n int) int
 ret
print f(1)
```

```error
E11@2:2 ret needs a value of type int
```

**Fix:** Return exactly one value of the declared type, or none in a function without a result.

## E12: Invalid or non-exhaustive `match`

A `match` expression lacks `else:`, or a match over a sum type does not list every variant (and has no `else:`).

```ark-error
type Token = Num int | Word str | End
t = Num(1)
match t
 Num n: print n
 Word w: print w
```

```error
E12@3:1 match not exhaustive: missing End
```

```ark-error
n = 3
x = match n
 1: 5
print x
```

```error
E12@2:5 match expression needs else
```

**Fix:** Add the missing variant arm, or an `else:` arm.

## E13: Not assignable

The left side of an assignment, or an argument to `swap`, is not a variable, field or element.

```ark-error
swap(1, 2)
```

```error
E13@1:6 not assignable
```

**Fix:** Assign to a variable, field or element.

## E14: `break`/`continue` outside a loop

`break` or `continue` appears where no loop encloses it.

```ark-error
break
```

```error
E14@1:1 break outside loop
```

**Fix:** Move the statement into a `while` or `for` body. Inside a `match` arm that is inside a loop it is fine.

## E15: Used before declaration

A top-level variable is read above the line that first assigns it.

```ark-error
print x
x = 1
```

```error
E15@1:7 x used before declaration
```

**Fix:** Move the assignment above its first use.

## E16: Nothing to catch

`else` follows an expression that can neither fail nor trap.

```ark-error
x = 5 else 3
```

```error
E16@1:7 else has nothing to catch
```

**Fix:** Remove the `else`. It is valid after fallible calls and after bounds-checked reads (`xs[i] else d`).

## B1: Constant index out of range

An index that is a constant is negative or not smaller than the known length.

```ark-error
a [3]int
print a[3]
```

```error
B1@2:9 index 3 >= len 3
```

**Fix:** Use a valid index. When the index is a variable, the check happens at run time instead (chapter 9).

## B2: Constant slice bounds invalid

A slice with constant bounds is negative, inverted (`lo > hi`) or longer than the known length.

```ark-error
s = "abc"
print s[2..1]
```

```error
B2@2:8 slice 2..1 is inverted
```

**Fix:** Fix the bounds so that `0 <= lo <= hi <= len`.

## M1: Arena escape

A value allocated inside a `scope` is stored somewhere that outlives it (an outer variable, a global, a field, a map or a slice that lives longer, or the return value).

```ark-error
type Item
 id int
keep Item
scope
 it = Item{id: 1}
 keep = it
print 1
```

```error
M1@6:9 escape: value does not outlive its scope
```

**Fix:** Copy the data you need out as plain values, or allocate the long-lived value outside the scope (chapter 10).

## X1: Invalid `extern`

The ABI is not `"C"`, an extern parameter has no type, or a parameter or result uses an unsupported type (struct, sum, array, slice, map).

```ark-error
extern "Rust"
 fn f(x int) int
print 1
```

```error
X1@1:1 unknown extern abi "Rust"
```

```ark-error
extern "C"
 fn abs(x) int
print 1
```

```error
X1@2:9 extern param x needs a type
```

**Fix:** Use `extern "C"`, give every parameter a scalar type, and pass structs field by field (chapter 12).

## U1: Module not found

`use` names a file that does not exist next to the current file or in any `-I` directory.

```ark-error
use nothere
print 1
```

```error
U1@1:1 module not found: nothere
```

**Fix:** Check the path (no `.ak` suffix; relative to the file with the `use`), or pass `-I dir`.

## U2: Import cycle

Modules import each other in a loop.

```ark
# file: a.ak
use b
fn a1 = 1
```

```ark
# file: b.ak
use a
fn b1 = 2
```

```ark-error
use a
print 1
```

```error
U2@2:1 import cycle: a -> b -> a
```

**Fix:** Move the shared code into a third module that both import.

## U3: Private or ambiguous name

A `_private` name is used from another module, or an unqualified name is defined by more than one loaded module.

```ark
# file: lib/counter.ak
fn _step n = n + 1
fn bump n = _step(n)
```

```ark-error
use lib/counter
print counter._step(1)
```

```error
U3@2:15 _step is private in counter
```

```ark
# file: lib/a.ak
fn name = "a"
```

```ark
# file: lib/b.ak
fn name = "b"
```

```ark-error
use lib/a
use lib/b
print name()
```

```error
U3@3:7 ambiguous name, qualify with module name
```

**Fix:** Call through a public function, or qualify the name with the module (`a.name()`).

## Driver and internal codes

These come from the `ark` driver rather than the language and are not produced by a source program, so they are not verified examples.

| Code | Meaning |
|---|---|
| `I1` | the input file cannot be read: `I1@0:0 cannot read missing.ak` |
| `C1` | the C compiler failed, or printed a warning under `--werror`: `C1@0:0 <first line of the C compiler message>`; `C1@0:0 no C compiler found` if neither `clang` nor `gcc` is installed |
| `ICE` | an internal compiler error (a bug in `arkc`). Please report it with the program that triggers it |

```bash
$ ark check missing.ak
I1@0:0 cannot read missing.ak
```

## Reading a diagnostic

- `E2@2:5 want int got str`: line 2, column 5 (1-based), the expression there has type `str` where `int` was required.
- Lines and columns refer to the file that contains the mistake, which for module errors is the module, not the main file.
- Generic (untyped) functions are checked **when they are called**, with the argument types of that call, so an error inside one is reported at the use that triggered it.
- A function that nothing calls is never checked.

## Common mistakes

> **Common mistakes**
>
> - **Fixing the last error first.** Later lines are often follow-ons of the first.
> - **Searching for the message text.** The code (`E8`) is the stable part; the message wording may be refined.
> - **Treating `C1` as a language error.** It means the generated C did not compile cleanly; with `--werror` even warnings count. Report it if your program uses no `extern`.

## Exercises

1. Which code do you get when you forget `?` after `read(path)`?
2. Which code do you get for `x = [1, 2, 3]` followed by `print x[7]`? What happens when the index is a variable instead?
3. Fix this program: `type P` / ` x int` / `p = P{x: 1}` / `print p.y`.

<details>
<summary>Solutions</summary>

**1.** `E8` (unhandled error).

**2.** `B1` at compile time (`index 7 >= len 3`). With a variable index the program compiles and traps at run time with `index out of bounds`, unless you add `else`.

**3.** `E6`: the struct has no `y`. Use `p.x` or add a field `y int` to the type.

```ark-error
type P
 x int
p = P{x: 1}
print p.y
```

```error
E6@4:9 P has no field y
```

</details>

---

Previous: [Chapter 13](13_prelude_reference.md) | Next: [Chapter 15: Idioms and patterns](15_idioms_and_patterns.md) | [Contents](README.md)
