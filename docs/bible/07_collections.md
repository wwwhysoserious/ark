# Chapter 7: Collections

`ark` has three collection types: **slices** (`[]T`, growable), **fixed arrays** (`[N]T`, size known at compile time) and **maps** (`map[K]V`, ordered hash tables). A string is a read-only slice of bytes and shares most slice operations.

## Slices: `[]T`

A slice is a pointer plus a length (`.len`, a `long`). Create one from a literal, with a zero declaration, or with `new`:

```ark
xs = [3, 1, 2]
ys []int
zs = new [4]int
print xs.len
print ys.len
print zs.len
print xs[0]
```

```output
3
0
4
3
```

An element type is inferred from the literal. An **empty** literal `[]` has no element type, so it is rejected (`S4`); declare it with a type instead (`ys []int`).

```ark-error
xs = []
```

```error
S4@1:6 empty array literal
```

`new [n]T` allocates `n` zeroed elements from the default arena ([chapter 10](10_memory.md)). The size can be a variable.

### Growing, reading, writing

`push` appends. Reading and writing use `[i]`; both are bounds-checked and trap when the index is out of range ([chapter 9](09_errors.md) shows how to catch that).

```ark
xs []int
for i in 5 xs.push(i * i)
xs[0] = 100
xs[4] += 1
print xs.len
print xs[0]
print xs[4]
print xs[xs.len - 1]
```

```output
5
100
17
17
```

There is no `pop`: take a sub-slice instead.

```ark
st = [1, 2, 3, 4]
top = st[st.len - 1]
st = st[..st.len - 1]
print "{top} {st.len}"
```

```output
4 3
```

### Slicing

`xs[a..b]` is a view of the same elements (no copy). `..b` and `a..` leave out an end. Because the view shares storage, writing through it changes the original.

```ark
xs = [10, 20, 30, 40, 50]
mid = xs[1..4]
print mid.len
print mid[0]
mid[0] = 99
print xs[1]
print xs[3..].len
```

```output
3
20
99
2
```

Pushing to a slice that is a view of another is safe: `push` copies when it has to grow, so it never overwrites elements outside the view.

### Comprehensions

`[expr for x in iterable]` builds a new slice. The iterable can be a slice, a string, a range or a number.

```ark
squares = [i * i for i in 1..6]
print squares.len
print squares[4]
```

```output
5
25
```

A comprehension has a single `for` clause and no filter. Adding `if` is a syntax error (the parser reads it as the start of a ternary):

```ark-error
squares = [1, 4, 9]
evens = [x for x in squares if x % 2 == 0]
```

```error
S4@2:42 want 'else' got ']'
```

### Slices of slices

Two-dimensional data is a slice of slices. Allocate the outer slice with `new`, then push into each row:

```ark
n = 3
adj = new [n][]int
adj[0].push(1)
adj[0].push(2)
adj[2].push(0)
for i in n print "{i}: {adj[i].len}"
```

```output
0: 2
1: 0
2: 1
```

## Fixed arrays: `[N]T`

When the size is a compile-time constant, a fixed array lives in static or stack storage and needs no allocator. It decays to a `[]T` when passed to a function or sliced.

```ark
buf [8]int
for i in 8 buf[i] = i * 2
print buf.len
print buf[7]
fn total xs
 t = 0
 for v in xs t += v
 t
print total(buf)
```

```output
8
14
56
```

A constant index that is out of range is rejected at compile time (`B1`):

```ark-error
a [3]int
print a[3]
```

```error
B1@2:9 index 3 >= len 3
```

## Sorting

`sort(xs)` sorts a slice of numbers or strings ascending, in place. `sorted(xs)` tells you whether it is already ordered.

```ark
xs = [5, 2, 9, 1]
print sorted(xs)
sort(xs)
print sorted(xs)
print "{xs[0]} {xs[3]}"
words = ["pear", "apple", "fig"]
words.sort
print words[0]
```

```output
false
true
1 9
apple
```

`sort(xs, cmp)` takes a comparison function with two arguments. It may return a `bool` (true when `a` should come before `b`) or an integer (negative, zero, positive, like `strcmp`). Use it to sort structs:

```ark
type Pair
 k str
 v int
fn by_v_desc a, b = a.v > b.v
ps = [Pair{k: "a", v: 1}, Pair{k: "b", v: 3}, Pair{k: "c", v: 2}]
ps.sort(by_v_desc)
for p in ps print "{p.k}={p.v}"
```

```output
b=3
c=2
a=1
```

## Splitting, joining, lines

Strings and slices of strings combine through `split`, `join` and `lines` ([chapter 13](13_prelude_reference.md)):

```ark
text = "one two  three"
parts = text.split("")
print parts.len
print parts.join("-")
csv = "a,b,,c"
print csv.split(",").len
rows = "x\ny\n".lines
print rows.len
```

```output
3
one-two-three
4
2
```

`split("")` splits on whitespace and drops empty fields. `split(sep)` with a real separator keeps empty fields (`"a,b,,c"` has four). `lines` splits at `\n` and does not produce a trailing empty line.

## Maps: `map[K]V`

A map associates keys with values and remembers insertion order. Allowed key types are `str`, `int`, `long`, `uint`, `ulong`, `byte` and `bool`.

```ark
m map[str]int
m["apple"] = 3
m["pear"] = 5
m["apple"] += 1
print m["apple"]
print m["missing"]
print m.len
print "pear" in m
print "kiwi" in m
```

```output
4
0
2
true
false
```

- Reading an absent key returns the **zero value** of `V` (`0`, `""`, ...) and does not insert it.
- `m[k] = v` inserts or replaces; `m[k] += 1` works as a counter.
- `k in m` tests membership; `m.len` is the number of keys.

A map can be created with a literal, and iterated with `for`:

```ark
ages = map[str]int{"ann": 31, "bob": 27}
for k in ages print k
for k, v in ages print "{k} is {v}"
```

```output
ann
bob
ann is 31
bob is 27
```

Keys come out in the order they were first inserted, not sorted. To print sorted keys, collect them into a slice and `sort` it:

```ark
m map[str]int
m["b"] = 2
m["a"] = 1
m["c"] = 3
keys []str
for k in m keys.push(k)
sort(keys)
for k in keys print "{k}={m[k]}"
```

```output
a=1
b=2
c=3
```

There is no delete operation in v0.2; build a new map when you need to remove entries.

## Common mistakes

> **Common mistakes**
>
> - **Empty literal `[]`.** It has no type; write `xs []int`.
> - **Using a slice before pushing to a copy.** `ys = xs` copies the pointer and length, not the elements. Both names then see writes; a later `push` on one may or may not reallocate.
> - **Expecting `m[k]` to fail for an absent key.** It returns zero. Test with `k in m` when absence matters.
> - **Counting on sorted map iteration.** Order is insertion order.
> - **Comprehension filters.** There is no `if` clause; use a loop with `push`.
> - **`new [n]T` with a negative or huge `n`.** There is no check beyond what `calloc` does.

## Exercises

1. Build a slice of the first ten cubes with a comprehension and print the last one.
2. Count how many times each word occurs in `"a b a c b a"` and print the counts in alphabetical order.
3. Sort the words `"pear"`, `"fig"`, `"apple"` by length (shortest first) with a comparison function.

<details>
<summary>Solutions</summary>

**1.**

```ark
cubes = [i * i * i for i in 1..11]
print cubes[cubes.len - 1]
```

```output
1000
```

**2.**

```ark
m map[str]int
for w in "a b a c b a".split("") m[w] += 1
keys []str
for k in m keys.push(k)
sort(keys)
for k in keys print "{k} {m[k]}"
```

```output
a 3
b 2
c 1
```

**3.**

```ark
fn shorter a, b = a.len < b.len
ws = ["pear", "fig", "apple"]
ws.sort(shorter)
print ws.join(" ")
```

```output
fig pear apple
```

</details>

---

Previous: [Chapter 6](06_functions.md) | Next: [Chapter 8: Structs and sum types](08_structs_and_sum_types.md) | [Contents](README.md)
