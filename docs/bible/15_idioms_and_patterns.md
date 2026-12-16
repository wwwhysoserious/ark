# Chapter 15: Idioms and patterns

Ten complete programs, each small enough to read in one go. They use only features from earlier chapters and show how the pieces fit together: read input, split it, keep state in slices, structs and maps, and report errors with `?`, `else` and `err`.

Every program in this chapter is compiled and run by `verify_bible.py`, and the output shown is the real output.

## 1. Word frequency

Count words in a file, then print them by descending count and alphabetically for ties. It combines `read`, `lines`, `split`, a `map[str]int`, a struct and `sort` with a comparison function.

```ark-data words.txt
the quick brown fox
jumps over the lazy dog
The dog barks
```

```ark
# args: words.txt
type Pair
 k str
 v int

fn before a, b = a.v > b.v or (a.v == b.v and a.k < b.k)

m map[str]int
for l in read(args[1])?.lines
 for w in l.trim.lower.split("") m[w] += 1
out []Pair
for k, v in m out.push(Pair{k: k, v: v})
out.sort(before)
for p in out print "{p.k}={p.v}"
```

```output
the=3
dog=2
barks=1
brown=1
fox=1
jumps=1
lazy=1
over=1
quick=1
```

## 2. CSV column sum

Parse numeric columns, skip the header, and tolerate bad rows by counting them. Note `else continue` as the one-line error policy.

```ark-data sales.csv
item,qty,price
apple,3,0.5
pear,x,0.8
fig,10,1.25
```

```ark
# args: sales.csv
total = 0.0
bad = 0
rows = read(args[1])?.lines
for i in 1..rows.len
 f = rows[i].split(",")
 q = int(f[1]) else
  bad++
  continue
 p = real(f[2]) else
  bad++
  continue
 total += real(q) * p
print "total {total:.2}"
print "bad rows {bad}"
```

```output
total 14.00
bad rows 1
```

## 3. Stack calculator (RPN)

A reverse-Polish calculator with a slice as the stack. `err` signals a malformed expression; the caller decides what to do.

```ark
fn eval(line str) long!
 st []long
 for tok in line.split("")
  if tok in ["+", "-", "*"]
   if st.len < 2 err
   b = st[st.len - 1]
   a = st[st.len - 2]
   st = st[..st.len - 2]
   match tok
    "+": st.push(a + b)
    "-": st.push(a - b)
    else: st.push(a * b)
  else
   st.push(long(tok)?)
 if st.len != 1 err
 st[0]

for expr in ["3 4 + 2 *", "5 1 2 + 4 * + 3 -", "1 +", "2 x"]
 v = eval(expr) else
  print "{expr} => error"
  continue
 print "{expr} => {v}"
```

```output
3 4 + 2 * => 14
5 1 2 + 4 * + 3 - => 14
1 + => error
2 x => error
```

## 4. Breadth-first search on a grid

BFS with a slice used as a queue (a head index instead of `pop`). The grid is a slice of strings; `dist` is a flat `new [n]int`.

```ark
grid = ["S.#.", "..#.", "...E"]
h = grid.len
w = grid[0].len
dist = new [h * w]int
for i in h * w dist[i] = -1
q []int
dist[0] = 0
q.push(0)
head = 0
found = -1
while head < q.len
 cur = q[head]
 head++
 y = cur / w
 x = cur % w
 if grid[y][x] == 'E'
  found = dist[cur]
  break
 for d in 4
  ny = y + [0, 1, 0, -1][d]
  nx = x + [1, 0, -1, 0][d]
  if ny < 0 or ny >= h or nx < 0 or nx >= w continue
  if grid[ny][nx] == '#' continue
  if dist[ny * w + nx] != -1 continue
  dist[ny * w + nx] = dist[cur] + 1
  q.push(ny * w + nx)
print "shortest path: {found}"
```

```output
shortest path: 5
```

## 5. Sieve of Eratosthenes

A fixed array of flags and a nested loop. `for j in ...` has no step, so the inner loop is a `while`.

```ark
n = 50
composite [51]bool
count = 0
for i in 2..n + 1
 if composite[i] continue
 count++
 j = i * i
 while j <= n
  composite[j] = true
  j += i
print "primes up to {n}: {count}"
```

```output
primes up to 50: 15
```

## 6. Run-length encoding

Building a string with a `[]byte`, reading runs by index, and printing a number inside text.

```ark
fn rle(s str) str
 out []byte
 i = 0
 while i < s.len
  j = i
  while j < s.len and s[j] == s[i] j++
  for c in str(j - i) out.push(c)
  out.push(s[i])
  i = j
 str(out)

print rle("aaabccdddd")
print rle("")
print rle("z")
```

```output
3a1b2c4d

1z
```

## 7. Binary search

Returns the index or `-1`. The midpoint avoids overflow by adding half the distance to `lo`.

```ark
fn find(xs []int, want int) int
 lo = 0
 hi = xs.len - 1
 while lo <= hi
  mid = lo + (hi - lo) / 2
  if xs[mid] == want ret mid
  if xs[mid] < want lo = mid + 1
  else hi = mid - 1
 -1

xs = [1, 3, 5, 7, 9, 11]
print find(xs, 7)
print find(xs, 4)
print find(xs, 1)
```

```output
3
-1
0
```

## 8. Memoised Fibonacci with a map

Maps default to zero for absent keys, which makes "not yet computed" a cheap test.

```ark
memo map[long]long
fn fib(n long) long
 if n < 2 ret n
 if n in memo ret memo[n]
 r = fib(n - 1) + fib(n - 2)
 memo[n] = r
 r

print fib(10)
print fib(50)
print fib(90)
```

```output
55
12586269025
2880067194370816120
```

## 9. A tokenizer with a sum type

A sum type models tokens; `match` turns them into text. This is the shape of most parsers: scan with an index, push tokens, and consume them with a match.

```ark
type Tok = Num int | Op byte | End

fn scan(s str) []Tok
 out []Tok
 i = 0
 while i < s.len
  c = s[i]
  if digit(c)
   n = 0
   while i < s.len and digit(s[i])
    n = n * 10 + int(s[i] - '0')
    i++
   out.push(Num(n))
  else
   if c != ' ' out.push(Op(c))
   i++
 out.push(End())
 out

for t in scan("12 + 7*30")
 match t
  Num n: print "num {n}"
  Op c: print "op {str([c])}"
  End: print "end"
```

```output
num 12
op +
num 7
op *
num 30
end
```

## 10. Binary search tree with structs

Structs are references, so `*Node` fields form a tree. The insert is recursive and returns the (possibly new) subtree root; an in-order walk prints sorted values.

```ark
type Node
 v int
 l *Node
 r *Node

fn insert(n *Node, v int) *Node
 if not n ret Node{v: v}
 if v < n.v n.l = insert(n.l, v)
 else n.r = insert(n.r, v)
 n

fn walk(n *Node)
 if not n ret
 walk(n.l)
 print n.v
 walk(n.r)

root *Node = nil
for v in [5, 2, 8, 1, 9, 3]
 root = insert(root, v)
walk(root)
```

```output
1
2
3
5
8
9
```

## Patterns worth remembering

- **One-line error policy**: `x = parse(s) else continue`, `else ret`, `else err "message"`.
- **Queues**: a slice plus a head index, instead of removing from the front.
- **Defaults without branches**: `m[k] += 1`, `x or= default`, `xs[i] else d`.
- **Flat 2-D data**: index with `y * w + x` in a single `new [h * w]T`.
- **Building text**: push bytes into a `[]byte`, convert with `str(...)`.
- **Mark early exits with `ret`**: because `if`/`else` yield no value, finish the function with an expression and use `ret` for the early cases.

## Common mistakes

> **Common mistakes**
>
> - **Counting on `pop`.** Use a head index or a sub-slice.
> - **Mutating a slice while ranging over it.** `push` may reallocate; iterate by index when you add elements.
> - **Forgetting `.trim` on input lines.** Stray `\r` or spaces make `int(s)` fail.
> - **Deep recursion.** There is no tail-call optimisation and no stack-overflow report.

## Exercises

1. Change program 3 so that it also supports `/` (integer division) and reports `error` on division by zero.
2. Change program 2 to print the quantity-weighted average price instead of the total.
3. Add a `depth(n *Node) int` function to program 10 and print the tree depth.

<details>
<summary>Solutions</summary>

**1.**

```ark
fn divide(a long, b long) long!
 if b == 0 err
 a / b

fn eval(line str) long!
 st []long
 for tok in line.split("")
  if tok in ["+", "-", "*", "/"]
   if st.len < 2 err
   b = st[st.len - 1]
   a = st[st.len - 2]
   st = st[..st.len - 2]
   match tok
    "+": st.push(a + b)
    "-": st.push(a - b)
    "*": st.push(a * b)
    else: st.push(divide(a, b)?)
  else
   st.push(long(tok)?)
 if st.len != 1 err
 st[0]
for e in ["8 2 /", "1 0 /"]
 v = eval(e) else
  print "error"
  continue
 print v
```

```output
4
error
```

**2.**

```ark
total = 0.0
qty = 0
for row in ["3,0.5", "10,1.25"]
 f = row.split(",")
 q = int(f[0])?
 total += real(q) * real(f[1])?
 qty += q
print "{total / real(qty):.3}"
```

```output
1.077
```

**3.**

```ark
type Node
 v int
 l *Node
 r *Node
fn insert(n *Node, v int) *Node
 if not n ret Node{v: v}
 if v < n.v n.l = insert(n.l, v)
 else n.r = insert(n.r, v)
 n
fn depth(n *Node) int
 if not n ret 0
 a = depth(n.l)
 b = depth(n.r)
 1 + (a if a > b else b)
root *Node = nil
for v in [5, 2, 8, 1, 9, 3]
 root = insert(root, v)
print depth(root)
```

```output
3
```

</details>

---

Previous: [Chapter 14](14_error_catalog.md) | Next: [Chapter 16: Cheatsheet](16_cheatsheet.md) | [Contents](README.md)
