# Chapter 12: FFI with C

Because `ark` compiles to C99, calling a C function is cheap: you declare its prototype in an `extern "C"` block and then call it like any `ark` function. This chapter shows the syntax, which types may cross the boundary, and where the limits are.

## Declaring C functions

An `extern "C"` header is followed by an indented list of `fn` signatures with **no body**. Every parameter needs a type; the return type is optional (no type means `void`).

```ark
extern "C"
 fn abs(x int) int
 fn labs(x long) long
 fn atoi(s str) int
print abs(-5)
print labs(-9000000000)
print atoi("123")
```

```output
5
9000000000
123
```

The functions come from the C library that is linked by default (libc). The prototype you write is emitted into the generated C verbatim (with the mapped types), and the call is checked against it by `ark`, so a wrong argument count is `E3` and a wrong type is `E2`.

## Libraries other than libc

Name the libraries on the `extern` line after the ABI string. `extern "C" "m"` links `-lm`, so the whole of `<math.h>` is available:

```ark
extern "C" "m"
 fn sqrt(x real) real
 fn pow(x real, y real) real
 fn hypot(a real, b real) real
 fn floor(x real) real
print sqrt(2.0)
print pow(2.0, 10.0)
print hypot(3.0, 4.0)
print "{floor(2.7):.1}"
print sqrt(16)
```

```output
1.41421
1024
5
2.0
4
```

Note the last line: an integer argument is converted to the declared parameter type (`real`).

You can also pass extra libraries on the command line: `ark build -l m main.ak -o main`.

## A complete example: great-circle distance

This is the `haversine` program from the repository's test suite, shortened. It uses four `libm` functions and an `ark` struct.

```ark
extern "C" "m"
 fn sin(x real) real
 fn cos(x real) real
 fn sqrt(x real) real
 fn atan2(y real, x real) real

type Coord
 lat real
 lon real

PI = 3.14159265358979323846
R_KM = 6371.0

fn rad(deg real) real = deg * PI / 180.0

fn haversine(a Coord, b Coord) real
 dlat = rad(b.lat - a.lat)
 dlon = rad(b.lon - a.lon)
 la1 = rad(a.lat)
 la2 = rad(b.lat)
 s1 = sin(dlat / 2.0)
 s2 = sin(dlon / 2.0)
 h = s1 * s1 + cos(la1) * cos(la2) * s2 * s2
 2.0 * R_KM * atan2(sqrt(h), sqrt(1.0 - h))

lisbon = Coord{lat: 38.7223, lon: -9.1393}
madrid = Coord{lat: 40.4168, lon: -3.7038}
print "{haversine(lisbon, madrid):.1} km"
```

```output
502.4 km
```

## Which types may cross the boundary

| `ark` type | C type | Notes |
|---|---|---|
| `int` `uint` | `int` `unsigned int` | |
| `long` `ulong` | `long` `unsigned long` | |
| `byte` | `unsigned char` | |
| `real` | `double` | |
| `bool` | `bool` | |
| `str` (parameter) | `const char *` | copied to a NUL-terminated buffer for the call |
| `str` (return) | `const char *` | read as a NUL-terminated string; not freed |
| `*T` | `T *` | allowed, but see the limits below |
| no return type | `void` | |

Not allowed: structs, sum types, fixed arrays, slices and maps, as parameters **or** results. They are `X1`:

```ark-error
type P
 x int
extern "C"
 fn use_p(p P) int
```

```error
X1@4:11 extern param type P not supported
```

## Rules and limits

- **The prototype must match the real one.** `ark` writes your declaration into the generated C file. If a standard header that the runtime already includes declares the same function differently (for example `getenv`, which returns `char *`, not `const char *`), the C compiler stops with `C1`. The same happens with variadic functions such as `printf` or `snprintf`: you cannot declare `...`.
- **Built-in C functions** such as `memset` may produce a `-Wbuiltin-declaration-mismatch` warning, which `--werror` turns into a `C1` failure. Wrap them in a tiny C helper or choose a different function.
- **Strings are copied** when passed in; do not expect a C function to modify an `ark` string, and do not keep a returned `str` past the next C call.
- **No callbacks.** You cannot pass an `ark` function to C.
- **No headers, no macros, no structs.** Only functions with plain scalar parameters.
- **Errors are your job.** C functions do not return `T!`; check `errno`-style results yourself.
- **Trust.** The checker cannot see what C does. A bad pointer in C crashes the process like it would in C.

Declaring something other than `"C"` is `X1`, and so is an untyped parameter:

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

## Mixing output

C's `puts` and `printf` write through the same C `stdout` buffer as `print`, so output order is preserved:

```ark
extern "C"
 fn puts(s str) int
puts("from C")
print "from ark"
```

```output
from C
from ark
```

## Common mistakes

> **Common mistakes**
>
> - **Forgetting the library name.** `sqrt` and friends live in `libm`: write `extern "C" "m"` (or pass `-l m`), or the linker fails.
> - **Leaving out a parameter type.** `fn abs(x) int` is `X1`.
> - **Passing structs or slices.** Not supported; pass the fields individually.
> - **Declaring variadics.** `printf`-style functions cannot be declared.
> - **Declaring a libc function with the wrong signature.** The C compiler reports `C1` with a "conflicting types" message.
> - **Assuming memory safety across the boundary.** `ark` cannot check C code.

## Exercises

1. Call `labs` on `-12345678901` and print it.
2. Print the cube root of 27 using `cbrt` from libm, rounded to one decimal.
3. Use `toupper` (takes and returns an `int`) to print the ASCII code of the upper-case form of `'q'`.

<details>
<summary>Solutions</summary>

**1.**

```ark
extern "C"
 fn labs(x long) long
print labs(-12345678901)
```

```output
12345678901
```

**2.**

```ark
extern "C" "m"
 fn cbrt(x real) real
print "{cbrt(27.0):.1}"
```

```output
3.0
```

**3.**

```ark
extern "C"
 fn toupper(c int) int
print toupper('q')
```

```output
81
```

</details>

---

Previous: [Chapter 11](11_modules.md) | Next: [Chapter 13: Prelude reference](13_prelude_reference.md) | [Contents](README.md)
