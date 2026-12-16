# Chapter 13: Prelude reference

The **prelude** is the set of functions that are always in scope: no `use`, no import. It lives in the repository's `core/` directory, and only the functions a program actually reaches are compiled. Every entry below gives the signature, what it does, an example (verified against the compiler) and the edge cases.

Because of UFCS ([chapter 6](06_functions.md)), `f(x, y)` can always be written `x.f(y)`, and `f(x)` as `x.f`.

| Group | Functions |
|---|---|
| Console and files | [`print`](#print), [`read`](#read), [`write`](#write), [`close`](#close), [`args`](#args) |
| Conversions | [`int`](#int-long-uint-ulong-byte-real), [`long`](#int-long-uint-ulong-byte-real), [`uint`](#int-long-uint-ulong-byte-real), [`ulong`](#int-long-uint-ulong-byte-real), [`byte`](#int-long-uint-ulong-byte-real), [`real`](#int-long-uint-ulong-byte-real), [`str`](#str) |
| Bytes | [`digit`](#digit-alpha-word), [`alpha`](#digit-alpha-word), [`word`](#digit-alpha-word) |
| Text | [`lower`](#lower), [`upper`](#upper), [`trim`](#trim), [`lines`](#lines), [`split`](#split), [`join`](#join) |
| Slices | [`push`](#push), [`sort`](#sort), [`sorted`](#sorted), [`len`](#len), [`swap`](#swap) |
| Network | [`listen`](#network-listen-accept-recv-send), [`accept`](#network-listen-accept-recv-send), [`recv`](#network-listen-accept-recv-send), [`send`](#network-listen-accept-recv-send) |

## print

`print(x)` writes `x` followed by a newline to standard output. It takes exactly one argument of a printable type: `str`, `[]byte`, any number, `bool` and `byte`. It returns nothing.

```ark
print "text"
print 42
print 2.5
print true
print 'A'
buf []byte
buf.push('o')
buf.push('k')
print buf
print 1234567.0
print 0.1 + 0.2
```

```output
text
42
2.5
true
65
ok
1.23457e+06
0.3
```

Edge cases:

- A `real` is printed with C's `%g` format (six significant digits): `1234567.0` shows as `1.23457e+06`. Use `{x:.2}` interpolation for exact control ([chapter 3](03_strings_and_text.md)).
- A `byte` prints as a number; `[]byte` prints as text.
- Structs, slices of non-bytes, maps and `nil` are not printable (`E2 cannot print T`); print their parts instead.
- Two arguments are `E3`; `print()` is `E3`.

```ark-error
type P
 x int
print P{}
```

```error
E2@3:7 cannot print P
```

## read

`read(path str) str!` reads a whole file into a string. It fails when the file cannot be opened or read, so it needs `?` or `else`.

```ark-data sample.txt
alpha
beta
```

```ark
# args: sample.txt
text = read(args[1])?
print text.lines.len
print read("missing.txt") else "no such file"
```

```output
2
no such file
```

Edge cases: a directory or a pipe is not a regular file and fails; `./prog < in.txt` works because `/dev/stdin` is a regular file in that case, but a real pipe does not. The returned string is not trimmed, so the final newline is part of it (use `.lines` or `.trim`).

## write

`write(path str, parts []str)!` creates or truncates the file and writes the concatenation of `parts`. It is fallible.

```ark
write("out.txt", ["ab", "cd", "\n"])?
print read("out.txt")?
write("out.txt", ["x"])?
print read("out.txt")?
```

```output
abcd

x
```

The file is replaced, never appended to. To write one string, wrap it in a slice: `write(p, [s])?`. To write numbers, interpolate first: `write(p, ["{n}\n"])?`.

## close

`close(fd int)` closes a file descriptor. Use it for the descriptors that `listen` and `accept` return. `read` and `write` open and close their own files, so you never close those.

## args

`args` is a `[]str` global. `args[0]` is the program name and `args[1]` the first argument.

```ark
# args: one two
print args.len
for i in 1..args.len print "{i}={args[i]}"
```

```output
3
1=one
2=two
```

Indexing past the end traps; use `args[2] else "default"` to read an optional argument ([chapter 9](09_errors.md)).

## int, long, uint, ulong, byte, real

`T(x)` converts `x` to type `T`. When `x` is a number it is a plain cast (wrapping for integers, truncating toward zero for `real` to integer). When `x` is a `str` the function **parses** it and the result is fallible (`T!`).

```ark
for s in ["42", "-5", "+5", " 5", "5 ", "5.0", "", "abc", "2147483648"]
 print "[{s}] int={int(s) else -999} long={long(s) else -999}"
print(real("1e3") else 0.0)
print(real("2.5x") else 0.0)
print(byte("255") else 0)
print(byte("256") else 0)
print(ulong("18446744073709551615") else 0)
print(uint("-1") else 0)
print(int(3.99))
print(long(7) << 40)
```

```output
[42] int=42 long=42
[-5] int=-5 long=-5
[+5] int=5 long=5
[ 5] int=5 long=5
[5 ] int=-999 long=-999
[5.0] int=-999 long=-999
[] int=-999 long=-999
[abc] int=-999 long=-999
[2147483648] int=-2147483648 long=2147483648
1000
0
255
0
18446744073709551615
0
3
7696581394432
```

Edge cases of the parsers:

- Leading white space is accepted; **trailing** characters of any kind (including a space) make the parse fail, so call `.trim` first on input you do not control.
- A sign (`+` or `-`) is accepted; a decimal point is **not** accepted by the integer parsers, but is by `real`.
- An empty string fails.
- `int` parsing of a number that is too large for 32 bits **wraps** (`"2147483648"` becomes `-2147483648`), and `uint`/`int` do not report range errors. `byte` does check its range (`"256"` fails); use `long` and range-check yourself when overflow matters.
- `real` accepts what C's `strtod` does, including exponents and hexadecimal (`"0x10"` is 16).

> **Note.** Type names are keywords, so `print int(x)` is a syntax error; write `print(int(x))` ([chapter 6](06_functions.md)).

## str

`str(x) str` converts a number, `bool` or byte slice to a string. For `[]byte` it makes a string view of the same bytes; for numbers it formats them the same way `print` does.

```ark
print(str(42) + "!")
print(str(true))
print(str(2.5))
buf []byte
buf.push('h')
buf.push('i')
s = str(buf)
print s.len
```

```output
42!
true
2.5
2
```

## digit, alpha, word

`digit(c byte) bool`, `alpha(c byte) bool`, `word(c byte) bool` classify one byte: `0-9`; `A-Za-z`; and `0-9A-Za-z` respectively. `word` does **not** include `_`. They take a `byte`, which is what `s[i]` and `for c in s` give you.

```ark
t = "a1_ Z"
for i in t.len
 c = t[i]
 print "[{t[i..i + 1]}] digit={digit(c)} alpha={alpha(c)} word={word(c)}"
```

```output
[a] digit=false alpha=true word=true
[1] digit=true alpha=false word=true
[_] digit=false alpha=false word=false
[ ] digit=false alpha=false word=false
[Z] digit=false alpha=true word=true
```

Only ASCII is classified; the bytes of a UTF-8 character are never letters.

## lower

`lower(s str) str` returns a lower-cased **copy**. Only ASCII letters change.

```ark
print "MiXeD 123".lower
print "".lower.len
```

```output
mixed 123
0
```

## upper

`upper(b []byte) []byte` upper-cases ASCII letters **in place** and returns the same bytes. Because it writes into its argument, pass a `[]byte` you own, not a string literal or a `str` that points into read-only data.

```ark
buf []byte
for c in "shout"
 buf.push(c)
upper(buf)
print buf
```

```output
SHOUT
```

Edge case: calling `upper` on a literal compiles but crashes at run time (the literal is in read-only memory). For a `str` that you want upper-cased, copy it into a `[]byte` first.

## trim

`trim(s str) str` removes spaces, tabs, `\r` and `\n` from both ends. It returns a view of the original, so it does not allocate.

```ark
print "  padded\t\r\n".trim.len
print "no-op".trim
print "   ".trim.len
```

```output
6
no-op
0
```

## lines

`lines(s str) []str` splits at `\n`. A final newline does not create an extra empty line; empty lines in the middle are kept; a `\r` directly before the `\n` is dropped, so files with Windows line endings work. `lines("")` is empty. The pieces are views of `s`; nothing is copied.

```ark
print "x\ny\n".lines.len
print "x\n\ny".lines.len
print "".lines.len
print "a\r\nb".lines[0].len
```

```output
2
3
0
1
```

## split

`split(s str, sep str) []str`. With an empty separator, `split` splits on runs of white space and **drops empty fields**. With a non-empty separator it splits exactly at each occurrence and **keeps empty fields**.

```ark
print " a  b ".split("").len
print "a,b,,c".split(",").len
print ",a,".split(",").len
print "".split(",").len
print "".split("").len
print "a--b--c".split("--").len
```

```output
2
4
3
1
0
3
```

The separator may be several bytes. The pieces are views of `s`.

## join

`join(parts []str, sep str) str` concatenates the parts with `sep` between them, allocating a new string.

```ark
parts = ["a", "b", "c"]
print parts.join("-")
print parts.join("").len
print(["only"].join(", "))
```

```output
a-b-c
3
only
```

`join` of an empty slice is the empty string. Remember that a slice literal cannot start a paren-less argument: write `print(["x"].join(","))` or assign it first.

## push

`push(xs, v)` appends `v` to a growable slice `[]T`, a `[]byte` or a `str`, growing it as needed from the ambient arena ([chapter 10](10_memory.md)). The element is converted to the slice's element type (for bytes, an integer is truncated to 0..255).

```ark
xs []int
xs.push(1)
push(xs, 2)
print xs.len
names []str
names.push("a")
s = ""
s.push(65)
b []byte
b.push(300)
print "{names.len} {s} {b[0]}"
```

```output
2
1 A 44
```

`push` is safe on a sub-slice: it copies instead of overwriting the elements after the slice. Pushing onto a fixed array `[N]T` is a type error.

## sort

`sort(a)` sorts a slice of numbers or strings in place, ascending. `sort(a, cmp)` sorts by a comparison function of two arguments: it may return a `bool` (true when the first should come before the second) or an integer (negative, zero or positive, like `strcmp`). The sort is not guaranteed to be stable.

```ark
fn by_len a, b = a.len - b.len
fn desc a, b = a > b
xs = [3, 1, 2]
xs.sort
print "{xs[0]}{xs[1]}{xs[2]}"
xs.sort(desc)
print "{xs[0]}{xs[1]}{xs[2]}"
ws = ["ccc", "a", "bb"]
ws.sort(by_len)
print ws.join(" ")
rs = [2.5, 1.5]
sort(rs)
print rs[0]
```

```output
123
321
a bb ccc
1.5
```

## sorted

`sorted(a) bool` is true when `a` is already in ascending order. It works on any slice of numbers or strings; an empty or one-element slice is sorted.

```ark
print sorted([1, 2, 2, 3])
print sorted([2, 1])
e []int
print sorted(e)
```

```output
true
false
true
```

## len

`len(x) long` is the same as `x.len`. It works on strings, slices, arrays and maps.

```ark
m map[str]int
m["a"] = 1
print len("abc")
print len([1, 2])
print len(m)
print "abc".len
```

```output
3
2
1
3
```

## swap

`swap(a, b)` exchanges the contents of two **places** (variables, elements, fields). Both arguments must be assignable.

```ark
xs = [1, 2, 3]
swap(xs[0], xs[2])
print xs[0]
a = "x"
b = "y"
swap(a, b)
print "{a}{b}"
```

```output
3
yx
```

Giving it a value that is not a place (`swap(1, 2)`) is `E13`.

## Network: listen, accept, recv, send

A minimal blocking TCP API (POSIX). All four are fallible. Descriptors are plain `int`s that you `close` yourself.

| Function | Meaning |
|---|---|
| `listen(port int) int!` | open a listening socket on `port`, return its descriptor |
| `accept(s int) int!` | wait for a client on listener `s`, return the connection |
| `recv(c int, b []byte) int!` | read up to `b.len` bytes into `b`; returns the count, **0 at end of stream** |
| `send(c int, b []byte)!` | write all of `b` |

The program below echoes one message and then reports the end of the stream. It is only **built** by the verifier because it needs a client to talk to; the exchange shown was run for real against a Python client.

```ark
# norun
port = int(args[1])?
s = listen(port)?
c = accept(s)?
buf = new [64]byte
n = recv(c, buf)?
print "got {n} bytes: {buf[..n]}"
send(c, buf[..n])?
n2 = recv(c, buf)?
print "eof {n2}"
close(c)
close(s)
```

```text
$ ./echo 45871 &            # server
$ python3 -c "import socket; s=socket.create_connection(('127.0.0.1',45871)); s.sendall(b'hello'); print(s.recv(64)); s.shutdown(socket.SHUT_WR)"
b'hello'
got 5 bytes: hello
eof 0
```

Edge cases: there is no timeout, no non-blocking mode, no UDP and no way to learn the peer address. A client that disconnects early makes `send` fail, which you handle with `else` like any other error.

## Common mistakes

> **Common mistakes**
>
> - **Forgetting `?` or `else` on `read`, `write`, `int(s)` and the network calls.** That is `E8`.
> - **Parsing input without `.trim`.** `int("5\n")` fails.
> - **Expecting `split(" ")` to collapse spaces.** Only `split("")` does that.
> - **Calling `upper` on a literal.** It writes in place and crashes.
> - **Relying on `sort` being stable.**
> - **Printing a slice.** Only byte slices are printable; loop and print the items.
> - **Trusting `int("3000000000")` to fail.** It wraps; use `long`.

## Exercises

1. Read a file given as the first argument and print how many words it contains.
2. Write the numbers 1 to 3, one per line, to `nums.txt`, read the file back and print the sum.
3. Print the words of `"the quick brown fox"` sorted by length (shortest first), joined with commas.

<details>
<summary>Solutions</summary>

**1.**

```ark-data words.txt
one two
three four five
```

```ark
# args: words.txt
n = 0
for l in read(args[1])?.lines
 n += l.split("").len
print n
```

```output
5
```

**2.**

```ark
write("nums.txt", ["1\n", "2\n", "3\n"])?
total = 0
for l in read("nums.txt")?.lines
 total += int(l)?
print total
```

```output
6
```

**3.**

```ark
fn shorter a, b = a.len < b.len
ws = "the quick brown fox".split("")
ws.sort(shorter)
print ws.join(",")
```

```output
the,fox,quick,brown
```

</details>

---

Previous: [Chapter 12](12_ffi_with_c.md) | Next: [Chapter 14: Error catalog](14_error_catalog.md) | [Contents](README.md)
