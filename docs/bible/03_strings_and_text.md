# Chapter 3: Strings and text

A `str` in `ark` is a pointer plus a length: a run of bytes that is **not** NUL-terminated and not assumed to be Unicode. Indexing gives bytes, `.len` counts bytes, and slicing never copies. This chapter shows how to build, cut and compare text.

## String literals and escapes

A string literal is written with double quotes. Escapes start with a backslash:

| Escape | Meaning |
|---|---|
| `\n` `\t` `\r` | newline, tab, carriage return |
| `\0` | NUL byte |
| `\\` `\"` `\'` | backslash and quotes |
| `\{` `\}` | literal braces (see interpolation below) |
| `\xHH` | the byte with hexadecimal value HH |

```ark
print "tab:\there"
print "quote: \"q\" backslash: \\"
print "braces: \{ and \}"
print "hex: \x41\x42\x43"
print "a\nb"
```

```output
tab:	here
quote: "q" backslash: \
braces: { and }
hex: ABC
a
b
```

Any other escape is `S5`:

```ark-error
print "bad \q escape"
```

```error
S5@1:12 bad escape \q
```

A string cannot span lines; an unterminated one is `S2`:

```ark-error
print "no end
```

```error
S2@1:7 unterminated string
```

## Interpolation

Inside a string, `{expr}` is replaced by the value of the expression. It works with strings, byte slices, all numbers and booleans. The expansion happens at compile time based on the static type, so there is no format runtime.

```ark
name = "ark"
n = 3
print "hello {name}, {n} + {n} = {n + n}"
print "ok? {n > 2}"
print "call: {name.len} {name.lower}"
```

```output
hello ark, 3 + 3 = 6
ok? true
call: 3 ark
```

A `real` accepts a precision after a colon: `{x:.2}` prints two digits after the point.

```ark
pi = 3.14159265
print "{pi}"
print "{pi:.2}"
print "{pi:.0}"
print "{2.0 / 3.0:.4}"
```

```output
3.14159
3.14
3
0.6667
```

Quotes may be nested inside the braces:

```ark
parts = ["x", "y"]
print "joined: {parts.join("-")}"
```

```output
joined: x-y
```

An unterminated `{` is `S2`:

```ark-error
print "value {1 + "
```

```error
S2@1:14 unterminated interpolation
```

## Length, indexing and the byte model

`s.len` is the number of bytes. `s[i]` is a `byte` (an unsigned 8-bit integer), so it prints as a number. A non-ASCII letter occupies several bytes.

```ark
s = "hello"
print s.len
print s[0]
print "caf\xc3\xa9".len
```

```output
5
104
5
```

`*s` is a shorthand for `s[0]`. It traps on an empty string, like any out-of-range index (see [chapter 9](09_errors.md)).

```ark
s = "hello"
print(*s)
```

```output
104
```

Negative indices do not exist: `s[-1]` is a compile-time `B1` when the index is a constant, and an out-of-range trap otherwise. Use `s[s.len - 1]` for the last byte.

```ark-error
s = "abc"
print s[-1]
```

```error
B1@2:9 index -1 < 0
```

## Slicing

`s[a..b]` is the half-open range from `a` up to but not including `b`. Either end may be omitted. A slice shares the original bytes; nothing is copied.

```ark
s = "hello world"
print s[0..5]
print s[..5]
print s[6..]
print s[2..4]
print s[3..3].len
```

```output
hello
hello
world
ll
0
```

Slice bounds are checked: `s[2..99]` traps at run time, and constant bounds that can never be valid are rejected at compile time (`B2`).

```ark-error
s = "abc"
print s[2..1]
```

```error
B2@2:8 slice 2..1 is inverted
```

To get one character as text, slice a single byte: `s[i..i+1]`.

```ark
s = "hello"
i = 1
print s[i..i + 1]
print s[i]
```

```output
e
101
```

## Comparing, joining and growing

`==`, `!=`, `<`, `<=`, `>`, `>=` compare strings byte by byte (lexicographically). `+` and `+=` concatenate and return a new string.

```ark
a = "apple"
b = "banana"
print a == b
print a < b
print "same" == "sa" + "me"
c = a + " and " + b
c += "!"
print c
```

```output
false
true
true
apple and banana!
```

`x in s` tests whether a byte occurs in a string, which is handy for classifying characters:

```ark
c = 'b'
print("abc".len)
print(c in "abc")
print(c in "xyz")
if c in "aeiou" print "vowel"
else print "consonant"
```

```output
3
true
false
consonant
```

`s++` drops the first byte of `s` (it advances the pointer). It is a cheap way to consume a string from the front:

```ark
s = "xyz"
s++
print s
s++
print s
```

```output
yz
z
```

## Building text with `[]byte`

A `str` cannot be modified in place. To build text one byte at a time, use a `[]byte`, push bytes onto it with `push`, and convert with `str(...)`. A `[]byte` also prints and interpolates as text, and `==` works between a `[]byte` and a `str`.

```ark
buf []byte
buf.push('h')
buf.push('i')
buf.push(33)
print buf
print buf.len
print(buf == "hi!")
s = str(buf)
print s
```

```output
hi!
3
true
hi!
```

`push` accepts a `byte` (a character literal or an integer 0..255). A fixed buffer such as `b [64]byte` is zeroed memory you can write into by index:

```ark
b [4]byte
b[0] = 'o'
b[1] = 'k'
print b[..2]
```

```output
ok
```

## Character classes and case

The prelude has `digit`, `alpha` and `word` for single bytes, and `lower`, `upper`, `trim` for text. Full details are in [chapter 13](13_prelude_reference.md).

```ark
s = "Hello, World 42"
n = 0
for c in s
 if alpha(c) n++
print n
print s.lower
print "  padded  ".trim.len
```

```output
10
hello, world 42
6
```

`upper` works **in place** on a `[]byte` (a literal string cannot be changed), and returns the same bytes:

```ark
buf []byte
for c in "shout"
 buf.push(c)
print upper(buf)
```

```output
SHOUT
```

## Converting to and from numbers

`str(x)` turns a number or bool into text. `int("..")`, `long("..")` and `real("..")` parse text and return an error value when it is not a number; handle it with `else` or `?` ([chapter 9](09_errors.md)).

```ark
print(str(42) + "!")
print(str(2.5))
print(int("123") else -1)
print(int("12x") else -1)
```

```output
42!
2.5
123
-1
```

## Common mistakes

> **Common mistakes**
>
> - **Expecting `s[i]` to be a one-character string.** It is a `byte` (a number). Use `s[i..i + 1]` for text.
> - **Treating `.len` as a character count.** It counts bytes; `"caf\xc3\xa9"` has length 5.
> - **Forgetting that `'a'` is not a string.** It is a `byte`, so `'a' + 1` is `98`, not `"ab"`.
> - **Using `s[-1]`.** Negative indices are rejected (`B1`). Use `s[s.len - 1]`.
> - **Calling `upper` on a literal or a `str`.** It rewrites the bytes in place, and a string literal lives in read-only memory, so the program crashes. Copy into a `[]byte` first, as above.
> - **Writing `{` in a message.** It starts an interpolation. Escape it as `\{`.

## Exercises

1. Print the last byte of `"hello"` as a number.
2. Build the string `"abc"` in a `[]byte` from the characters `'a'`, `'b'`, `'c'`, and print its length and the text.
3. Count how many digits a string contains (`"a1b22c333"`), then print the digits only, with `{...}` interpolation.

<details>
<summary>Solutions</summary>

**1.**

```ark
s = "hello"
print s[s.len - 1]
```

```output
111
```

**2.**

```ark
buf []byte
buf.push('a')
buf.push('b')
buf.push('c')
print "{buf.len} {buf}"
```

```output
3 abc
```

**3.**

```ark
s = "a1b22c333"
n = 0
digits []byte
for c in s
 if digit(c)
  n++
  digits.push(c)
print "count={n} digits={digits}"
```

```output
count=6 digits=122333
```

</details>

---

Previous: [Chapter 2](02_types_and_variables.md) | Next: [Chapter 4: Operators](04_operators.md) | [Contents](README.md)
