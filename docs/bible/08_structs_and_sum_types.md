# Chapter 8: Structs and sum types

`type` declares two kinds of user-defined types: **structs** (a record of named fields) and **sum types** (a value that is exactly one of several variants, each with an optional payload).

## Structs

Declare a struct with an indented list of `name type` fields. Type names start with an uppercase letter by convention.

```ark
type Point
 x int
 y int

p = Point{x: 3, y: 4}
print p.x
print p.y
p.x = 10
print p.x + p.y
```

```output
3
4
14
```

A struct literal is `Name{field: value, ...}`. Fields you leave out are zeroed, and the literal may be empty:

```ark
type Point
 x int
 y int
a = Point{x: 1}
b = Point{}
print "{a.x} {a.y} {b.x}"
```

```output
1 0 0
```

### Default values

A field may carry a default with `= expr`. Defaults apply to any literal that omits the field, and to `new`.

```ark
type Config
 name str = "none"
 retries int = 3
 verbose bool

c = Config{name: "ark"}
print "{c.name} {c.retries} {c.verbose}"
d = Config{}
print "{d.name} {d.retries}"
```

```output
ark 3 false
none 3
```

### Reference semantics and `new`

A struct value is a **reference** to memory in an arena ([chapter 10](10_memory.md)). Assigning it to another variable or passing it to a function does not copy the fields; both names see later writes.

```ark
type Counter
 n int
fn bump c
 c.n++
a = Counter{}
b = a
bump(a)
bump(b)
print a.n
```

```output
2
```

`new T` allocates a zeroed (default-valued) struct and returns a reference to it. It is equivalent to an empty literal, but it can be directed to a particular arena with `new T in a`.

```ark
type Counter
 n int
c = new Counter
c.n = 5
print c.n
```

```output
5
```

A struct reference is **truthy** when it is not `nil`, so linked structures are traversed with a `while`:

```ark
type Node
 v int
 next *Node
a = Node{v: 1}
b = Node{v: 2, next: a}
cur = b
while cur
 print cur.v
 cur = cur.next
```

```output
2
1
```

`*Node` is a pointer type. A field that refers to another value of the struct's own type is written as a pointer.

### Structs stored inline in slices

A `[]T` of structs stores the structs themselves, one after another, not references to them. Consequences:

- `xs[i]` and the loop variable of `for p in xs` refer to the stored struct, so writing a field changes the slice.
- `xs[i] = value` **copies** the fields into the slot.

```ark
type P
 n int
xs = [P{n: 1}, P{n: 2}]
for p in xs p.n *= 10
xs[0].n += 1
print xs[0].n
print xs[1].n
q = P{n: 7}
xs[1] = q
q.n = 99
print xs[1].n
```

```output
11
20
7
```

This makes arrays of small structs cache friendly and allocation free. It also means `xs.push(q)` copies `q`.

A call that returns a struct stored in a slice (or map) can also be the target of an assignment, which copies into the stored element:

```ark
type P
 n int
fn find xs, i = xs[i]
xs = [P{n: 1}, P{n: 2}]
find(xs, 1) = P{n: 5}
print xs[1].n
m map[str]P
m["a"] = P{n: 1}
m["a"].n = 4
print m["a"].n
```

```output
5
4
```

### Structs and functions

Return a struct to give a function more than one result:

```ark
type MinMax
 lo int
 hi int
fn bounds xs
 r = MinMax{lo: xs[0], hi: xs[0]}
 for v in xs
  if v < r.lo r.lo = v
  if v > r.hi r.hi = v
 r
b = bounds([4, 9, 2, 7])
print "{b.lo}..{b.hi}"
```

```output
2..9
```

Unknown fields are `E6`:

```ark-error
type Point
 x int
p = Point{x: 1}
print p.z
```

```error
E6@4:9 Point has no field z
```

## Sum types

A sum type lists its **variants** after `=`, separated by `|`. A variant is either a bare name or a name followed by the type of its payload.

```ark
type Token = Num int | Word str | End
```

Build a value by calling the variant like a function, with no argument for a payload-less variant: `Num(5)`, `Word("hi")`, `End()`.

Inspect it with `match`. The pattern `Num n` binds the payload to `n`; a payload-less pattern is just the name. All variants must be handled, or the match needs an `else:` arm (`E12` otherwise).

```ark
type Token = Num int | Word str | End

fn show t Token
 match t
  Num n: print "number {n}"
  Word w: print "word {w}"
  End: print "end"

show(Num(5))
show(Word("hi"))
show(End())
```

```output
number 5
word hi
end
```

A sum type can hold structs as payloads too, and values can be stored in slices:

```ark
type Expr = Lit int | Neg int | Nop

fn eval e Expr
 match e
  Lit n: ret n
  Neg n: ret -n
  Nop: ret 0

items = [Lit(4), Neg(9), Nop()]
total = 0
for e in items total += eval(e)
print total
```

```output
-5
```

If you forget a variant:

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

Sum types hold at most one payload per variant. Use a struct as the payload when a variant needs several fields.

## Common mistakes

> **Common mistakes**
>
> - **Assuming a struct assignment copies.** `b = a` shares the same struct. Build a new literal to get an independent copy.
> - **Comparing structs with `==`.** It compares identity (are these the same object?), not fields: two separate `P{}` values are not equal. Compare fields explicitly.
> - **Linking structs without a pointer.** Write `next *Node` for a field that refers to another node; that is the form the examples and the rosetta programs use.
> - **Forgetting `()` on a payload-less variant.** `End()` builds the value; a bare `End` is `E1 undefined End`.
> - **Reading the payload without `match`.** There is no field access on a sum value; use a pattern.
> - **Missing variants.** `E12 match not exhaustive: missing X` lists the first uncovered variant.

## Exercises

1. Declare a `Rect` with `w` and `h` (default 1 each) and print the area of `Rect{w: 3}`.
2. Write `type Cmd = Push int | Pop | Add` and a function that prints a description of each.
3. Store three `Rect`s in a slice, double every width with a loop, and print the widths.

<details>
<summary>Solutions</summary>

**1.**

```ark
type Rect
 w int = 1
 h int = 1
r = Rect{w: 3}
print r.w * r.h
```

```output
3
```

**2.**

```ark
type Cmd = Push int | Pop | Add
fn describe c Cmd
 match c
  Push n: print "push {n}"
  Pop: print "pop"
  Add: print "add"
describe(Push(7))
describe(Pop())
describe(Add())
```

```output
push 7
pop
add
```

**3.**

```ark
type Rect
 w int = 1
 h int = 1
rs = [Rect{w: 1}, Rect{w: 2}, Rect{w: 3}]
for r in rs r.w *= 2
for r in rs print r.w
```

```output
2
4
6
```

</details>

---

Previous: [Chapter 7](07_collections.md) | Next: [Chapter 9: Errors](09_errors.md) | [Contents](README.md)
