# Glossary

Short definitions of the words this book uses. See the [index](index.md) to find where each one is explained.

**ambient arena.** The arena that `new`, struct literals and `push` allocate from: the innermost `scope`, or the default arena when there is none.

**arena.** A region of memory that hands out zeroed blocks and releases all of them at once. `ark` has no `free`; lifetimes are arenas. See [chapter 10](10_memory.md).

**array (fixed).** `[N]T`, a sequence of `N` elements whose size is a compile-time constant. It decays to a slice when passed around.

**byte.** An unsigned 8-bit integer (`u8`). Character literals such as `'a'` are bytes.

**C99 backend.** `ark` compiles to C99 source, then calls `gcc` or `clang`. `ark emit-c` shows the generated C.

**comprehension.** `[expr for x in it]`, an expression that builds a slice. It has no filter clause.

**default arena.** The arena that lives until the process exits; used when no `scope` is active.

**diagnostic.** A compiler message in the form `CODE@LINE:COL message`. See [chapter 14](14_error_catalog.md).

**error value.** The failure half of a `T!` result: a small integer code. There is no error object.

**escape.** Storing a value that belongs to a `scope` arena into something that outlives the scope. The compiler rejects it with `M1`.

**fallible.** A function or expression whose result type is `T!`; it must be handled with `?` or `else`.

**FFI.** Foreign function interface: calling C through `extern "C"` ([chapter 12](12_ffi_with_c.md)).

**implicit generics.** Parameters without types. The compiler generates one copy of the function for every distinct combination of argument types it sees.

**inline struct.** A struct stored by value inside a slice or fixed array rather than behind a pointer.

**module.** An `.ak` file that other files load with `use`. A module contains definitions: `fn`, `type`, `use`, `extern`.

**monomorphisation.** Generating a separate compiled copy of a generic function per concrete argument-type combination.

**paren-less call.** A call used as a statement with its parentheses omitted: `print x`.

**prelude.** The always-visible functions in `core/` (`print`, `read`, `sort`, ...). See [chapter 13](13_prelude_reference.md).

**private name.** A name that begins with `_`; it is visible only inside its own module.

**ret.** Return from a function. At top level `ret N` ends the program with status `N`.

**slice.** `[]T`, a pointer and a length (`.len`). Slicing `a[i..j]` creates a view without copying. A `str` is a slice of bytes.

**sum type.** A type that is exactly one of several variants, each with an optional payload: `type T = A int | B`.

**top-level statements.** Statements written outside any function in the entry file. Together they form the implicit `main`.

**trap.** A run-time abort, for example an out-of-bounds index: the program prints one line to standard error and aborts.

**tree-shaking.** Compiling only the functions the program can reach, from the user's code and from the prelude.

**truthiness.** Conditions accept more than `bool`: a number is true when non-zero, a string or slice when non-empty, a pointer when non-nil.

**UFCS.** Uniform function call syntax: `x.f(y)` means `f(x, y)` and `x.f` means `f(x)`.

**variant.** One alternative of a sum type. It is built like a call (`Num(5)`) and taken apart with `match`.

**wrapping.** Integer overflow wraps around in two's complement; there is no overflow check.

---

[Contents](README.md) | [Index](index.md)
