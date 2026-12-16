# Chapter 10: Memory

`ark` has no garbage collector and no `free`. Memory comes from **arenas**: a region that hands out zeroed memory and releases all of it at once. This chapter explains the default arena, `scope`, explicit arenas, the escape rule (`M1`) and `finally`. It also says plainly what the language does **not** guarantee.

## The default arena

Everything that allocates (`new`, struct literals, `push`, `new [n]T`, slicing builders, maps) takes memory from the **ambient arena**. When no `scope` is active that is the *default arena*, which lives until the process exits. A short-lived command-line tool never needs to free anything.

```ark
type Item
 id int
total = 0
for i in 1000
 it = Item{id: i}
 total += it.id
print total
```

```output
499500
```

The thousand `Item`s above stay allocated until the program ends. For a loop that runs millions of times, or a long-running server, wrap the body in a `scope`.

## `scope`: free at the end of a block

A bare `scope` starts a block. Every allocation inside it (including calls to functions you make from inside it) comes from a fresh arena, and the whole arena is released when the block ends, whether it ends normally, with `break`, `continue`, `ret` or `err`.

```ark
type Item
 id int
total = 0
for i in 1000
 scope
  it = Item{id: i}
  total += it.id
print total
```

```output
499500
```

Values of plain numbers (`total`) are not arena memory, so assigning them to outer variables is always fine.

## The escape rule (`M1`)

A value allocated inside a `scope` dies with it. The compiler therefore forbids storing it anywhere that lives longer: an outer variable, a global, a field or element of a longer-lived value, a map, or the return value of a function.

```ark-error
type Item
 id int
keep Item
for i in 3
 scope
  it = Item{id: i}
  keep = it
print keep.id
```

```error
M1@7:10 escape: value does not outlive its scope
```

Returning a scope-allocated value is also an escape:

```ark-error
type Item
 id int
fn make n
 scope
  it = Item{id: n}
  ret it
print make(1).id
```

```error
M1@6:7 escape: value does not outlive its scope
E2@7:7 want value got void
```

(The second diagnostic line is a follow-on of the first.) Storing into a longer-lived slice or map is caught as well:

```ark-error
type Item
 id int
keep []Item
for i in 2
 scope
  keep.push(Item{id: i})
print keep.len
```

```error
M1@6:8 escape: value does not outlive its scope
```

To keep data past the end of a scope, copy the **numbers** out (as in `total += it.id` above), or allocate the long-lived part *outside* the scope.

## Named arenas: `scope a` and `new T in a`

`scope a` starts a block and names its arena `a`. Inside it you can allocate explicitly with `new T in a` (and `new [n]T in a`), which is useful when you want some values in `a` and others in an outer arena.

```ark
type Item
 id int
scope a
 p = new Item in a
 p.id = 4
 xs = new [3]int in a
 xs[2] = 9
 print p.id + xs[2]
print "after the scope"
```

```output
13
after the scope
```

`new T` without `in` uses the ambient arena (the innermost scope, or the default arena). A reference into arena `a` may not be stored in an outer variable either:

```ark-error
type Item
 id int
outer Item
scope a
 q = new Item in a
 outer = q
print 1
```

```error
M1@6:10 escape: value does not outlive its scope
```

## `finally`: cleanup at block exit

`finally stmt` registers one simple statement to run when the **enclosing block** exits, for any reason. Several `finally`s in a block run in reverse order (last registered, first run), and they run before the scope's arena is released.

```ark
fn work
 finally print "closing"
 print "working"
work()
for i in 2
 finally print "end of iteration {i}"
 print "iteration {i}"
scope
 finally print "first registered"
 finally print "second registered"
 print "inside the scope"
```

```output
working
closing
iteration 0
end of iteration 0
iteration 1
end of iteration 1
inside the scope
second registered
first registered
```

`finally` is also how you bump a counter or close a descriptor reliably when a loop body can `continue`:

```ark
done = 0
for i in 5
 finally done++
 if i % 2 continue
 print "odd-free {i}"
print done
```

```output
odd-free 0
odd-free 2
odd-free 4
5
```

## Allocation sizes and layout

`new [n]T` returns a zeroed slice of `n` elements. A `[N]T` array declared in a function (`buf [4096]byte`) is not heap memory at all; it lives in the function's frame (or in static storage at top level).

Slices created by slicing or by literals share memory with their source. A `push` on a slice that has no spare capacity allocates a larger buffer in the ambient arena and copies the elements, which is why a long loop of pushes inside a long-lived `scope` can use memory proportional to the sum of all intermediate buffers.

## What `ark` does **not** guarantee

The language is small on purpose. Be clear about the limits before you rely on it:

- **No ownership or borrow checking.** Two names can refer to the same struct or slice; writes through one are visible through the other. Nothing stops you from keeping a stale view of data you later reuse.
- **No data-race checking.** There are no threads in the language. If you create them through `extern "C"` (pthreads), you are responsible for synchronisation, exactly as in C.
- **`M1` is a static, conservative escape check, not a proof of memory safety.** It tracks values that come from a `scope` arena through assignments, fields, elements, returns and calls to ark functions. It does not follow pointers returned by C functions, and it cannot see what foreign code does with a pointer you give it.
- **Bounds checks cover indices, slices and `*s`**, but they can be switched off with `ark build --no-bounds`. Integer overflow silently wraps. Dividing by zero at run time is not checked (the process dies with `SIGILL` on x86).
- **Dereferencing `nil` is not checked.** `n.v` on a `nil` struct crashes with a segmentation fault, just as in C. Test `if n` before you follow a pointer.
- **The default arena never frees.** A program that allocates in an unbounded loop outside any `scope` will grow until it runs out of memory.
- **No destructors.** `finally` runs a statement; it does not know about the objects you allocated.

If you need guarantees beyond these, choose a different language. If you want a compact language and are willing to own the risks, this model is simple to reason about: *the arena is the lifetime*.

## Common mistakes

> **Common mistakes**
>
> - **Leaking in a hot loop.** Allocating in a loop without a `scope` keeps everything until exit.
> - **Trying to keep a scoped struct.** `M1`: copy the fields you need into outer variables, or allocate it outside the scope.
> - **Putting `scope` in the wrong place.** The scope must be *inside* the loop body to free per iteration; around the loop it frees only once.
> - **Assuming `finally` runs at function end when nested.** It runs at the end of the *block* that contains it.
> - **Expecting `scope` to free a `[N]T` array.** Fixed arrays are not arena memory.
> - **Believing a successful build means the program is memory safe.** It means the checker found no escape it understands.

## Exercises

1. Sum `i * i` for `i` in `0..100000` allocating a one-field struct per iteration, with each struct freed at the end of its iteration.
2. Make `fn f` print `enter`, then `leave` (using `finally`), and call it from a loop twice.
3. Show that returning a scoped struct is rejected, then fix it by returning the field value instead.

<details>
<summary>Solutions</summary>

**1.**

```ark
type S
 v long
total long = 0
for i in 100000
 scope
  s = S{v: long(i) * i}
  total += s.v
print total
```

```output
333328333350000
```

**2.**

```ark
fn f
 print "enter"
 finally print "leave"
f()
f()
```

```output
enter
leave
enter
leave
```

(The `finally` is written after the `print` here; it is registered when execution reaches it and still runs at exit.)

**3.**

```ark
type Item
 id int
fn make n
 scope
  it = Item{id: n}
  ret it.id
print make(7)
```

```output
7
```

</details>

---

Previous: [Chapter 9](09_errors.md) | Next: [Chapter 11: Modules](11_modules.md) | [Contents](README.md)
