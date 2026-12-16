# Chapter 11: Modules

A program can be split over several `.ak` files. A **module** is a file whose functions, types and `extern` declarations other files can use. There are no package manifests: a module is found by its path.

> The examples in this chapter are multi-file. A block that starts with `# file: path.ak` is a module saved at that path (relative to the main program); the next block is the main program that uses it.

## `use`

`use name` loads `name.ak` from the directory of the file that contains the `use`. `use dir/name` loads `dir/name.ak`. A module is always referred to by its **last path component**.

```ark
# file: lib/mathx.ak
fn sq x = x * x
fn cube x = x * sq(x)
```

```ark
use lib/mathx
print mathx.sq(4)
print cube(3)
```

```output
16
27
```

You can call a module's public functions two ways:

- **Qualified**: `mathx.sq(4)`. Always unambiguous.
- **Unqualified**: `cube(3)`, when the name is unique among everything the program has loaded.

Types are used in the same way, qualified (`mathx.Vec{x: 1}`) or bare (`Vec{x: 1}`).

```ark
# file: lib/geom.ak
type Vec
 x int
 y int
fn len2 v Vec = v.x * v.x + v.y * v.y
```

```ark
use lib/geom
a = geom.Vec{x: 3, y: 4}
b = Vec{x: 1, y: 1}
print geom.len2(a)
print len2(b)
```

```output
25
2
```

A dotted path is an alternative spelling of the slash form:

```ark
# file: lib/geom.ak
type Vec
 x int
 y int
fn len2 v Vec = v.x * v.x + v.y * v.y
```

```ark
use lib.geom
print geom.len2(geom.Vec{x: 3, y: 4})
```

```output
25
```

## The prelude needs no `use`

The functions in `core/` (`print`, `read`, `sort`, ...) are always visible. Writing `use io`, `use fs`, `use str`, `use net`, `use mem` or `use sys` is accepted and does nothing, so code written for another convention still compiles.

```ark
use io
use str
print "still works"
```

```output
still works
```

## Private names

A name that starts with `_` is private to its module. Other files cannot call it; the compiler says `U3`.

```ark
# file: lib/counter.ak
fn _step n = n + 1
fn bump n = _step(_step(n))
```

```ark
use lib/counter
print bump(0)
```

```output
2
```

```ark
# file: lib/counter.ak
fn _step n = n + 1
fn bump n = _step(_step(n))
```

```ark-error
use lib/counter
print counter._step(1)
```

```error
U3@2:15 _step is private in counter
```

The same prefix rule applies to types and to functions that are only helpers. Public names are everything else.

## Name clashes

Two modules may define the same name. Qualified calls are always fine. An **unqualified** call to a name defined by more than one loaded module is `U3` (ambiguous):

```ark
# file: lib/a.ak
fn name = "from a"
```

```ark
# file: lib/b.ak
fn name = "from b"
```

```ark
use lib/a
use lib/b
print a.name()
print b.name()
```

```output
from a
from b
```

```ark
# file: lib/a.ak
fn name = "from a"
```

```ark
# file: lib/b.ak
fn name = "from b"
```

```ark-error
use lib/a
use lib/b
print name()
```

```error
U3@3:7 ambiguous name, qualify with module name
```

Prefer qualified calls whenever two modules could define the same word.

## Search paths: `-I`

Without options, `use` looks next to the file that contains it. `-I dir` (repeatable) adds more directories to search. This is how you share a library directory between programs.

```bash
ark build -I libs main.ak -o main
```

```ark
# file: libs/extra.ak
fn extra = 99
```

```ark
# flags: -I libs
use extra
print extra()
```

```output
99
```

`ark check` and `ark emit-c` accept `-I` too.

## Missing modules and cycles

A module that cannot be found is `U1`. Modules that import each other in a loop are `U2`.

```ark-error
use nothere
print 1
```

```error
U1@1:1 module not found: nothere
```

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

## What a module may contain

A module file should hold **definitions**: `fn`, `type`, `use` and `extern`. Top-level *variables* in a module are not visible to any other file, and (in v0.2) not even to the module's own functions. Keep constants as zero-argument functions:

```ark
# file: lib/limits.ak
fn max_items = 100
fn scale x = x * max_items()
```

```ark
use lib/limits
print limits.scale(3)
```

```output
300
```

Only the **entry** file's top-level statements run. Statements at the top of an imported module are not part of the program.

## Tree-shaking

Only the functions the program can actually reach are translated to C. A module with fifty helpers adds nothing for the ones you never call. You can see it with `emit-c`:

```ark
# file: lib/two.ak
fn used a, b = a * b + 1
fn unused a = a - 1
```

```ark
use lib/two
x = 6
print two.used(x, 7)
```

```output
43
```

```bash
$ ark emit-c main.ak | grep -n "used"
14:static int32_t akm_lib_two_used(int32_t a, int32_t b);
16:static int32_t akm_lib_two_used(int32_t a, int32_t b) {
22:    int32_t _c1 = akm_lib_two_used(g_x, 7);
```

`unused` does not appear anywhere in the generated C. The same applies to the prelude: a program that never calls `sort` contains no sort code, which keeps small tools small.

A consequence worth remembering: a function nothing reaches is **not type-checked** either, so an error inside it appears only once you call it.

## Layout advice

- One module per file; name the file after what it offers (`geom.ak`, `fmt.ak`).
- Keep modules in a `lib/` directory next to the entry file, or in a shared directory passed with `-I`.
- Export a small set of functions and mark the helpers `_private`.
- Use qualified names in the entry file when you load more than two modules.

## Common mistakes

> **Common mistakes**
>
> - **Writing `use "lib/geom"` or adding `.ak`.** The path is bare: `use lib/geom`.
> - **Calling a private helper from outside.** `U3`; remove the underscore or add a public wrapper.
> - **Unqualified clash.** Two modules that define the same name make the bare name ambiguous; qualify it.
> - **Putting variables in a module.** They are not exported. Use zero-argument functions.
> - **Forgetting `-I`.** The `use` is resolved relative to the *file that contains it*, not to the working directory.
> - **Circular imports.** `U2`: move the shared code into a third module.

## Exercises

1. Create a module `lib/text.ak` with `fn shout s = s.lower + "!"` and call it from a main program.
2. Add a private helper `_pad` to that module and make a public function use it. Verify that calling `_pad` from main is rejected.
3. Put the module under `libs/` and use it with the `-I libs` flag.

<details>
<summary>Solutions</summary>

**1.**

```ark
# file: lib/text.ak
fn shout s = s.lower + "!"
```

```ark
use lib/text
print text.shout("HEY")
```

```output
hey!
```

**2.**

```ark
# file: lib/text2.ak
fn _pad s = " " + s
fn indent s = _pad(_pad(s))
```

```ark
use lib/text2
print text2.indent("x")
```

```output
  x
```

```ark
# file: lib/text2.ak
fn _pad s = " " + s
fn indent s = _pad(_pad(s))
```

```ark-error
use lib/text2
print text2._pad("x")
```

```error
U3@2:13 _pad is private in text2
```

**3.**

```ark
# file: libs/text3.ak
fn shout s = s.lower + "!"
```

```ark
# flags: -I libs
use text3
print text3.shout("HEY")
```

```output
hey!
```

</details>

---

Previous: [Chapter 10](10_memory.md) | Next: [Chapter 12: FFI with C](12_ffi_with_c.md) | [Contents](README.md)
