# ark v0.2 Agent Spec
ark build --werror f.ak -o out | ark check | ark emit-c

## Layout & Modules
1 space/indent (max +1, no mixed tabs); no ;/{} blocks; # comments.
Top-level stmts = implicit fallible main (?/err ok; ret 0 exits); fn/type/use/extern top-level; fns see earlier globals.
use mod | dir/mod (rel/-I; io/fs/str/net/mem/sys no-op); _ private; mod.x or public names; tree-shaken.
Keywords: fn type use extern finally if elif else for while match in ret err break continue scope new and or not true false nil int long uint ulong byte real bool str map.

## Types & Vars
int/long/uint/ulong/byte (i32/i64/u32/u64/u8), real(f64), bool, str({p,n} non-NUL []byte), []T (.len long), [N]T (const N, decays to []T), *T.
map[K]V (ordered; K: str/int/long/uint/ulong/byte/bool): m map[str]int or map[str]int{"a":1}; m[k](0 absent), m[k]=v, m[k]+=1, k in m, m.len.
Struct (*T arena; inline in []T/[N]T: a[i]/for-x mut refs, a[i]=v copies): type T fields (v int=0); Pair{k:s,v:1}, new Pair.
Sum: type Tok = Id str | Num int | End -> Id(s), End().
Vars (mut): first = infers (a,b=1,2); zero n,o int, buf [256]byte, xs []int; typed x long=0, xs []int=nil (x=nil->E7).
new [n]T zeroed []T; [1,2]; [e for x in it]->[]T; empty [] is S4 (xs []T + push).

## Strings & Ops
"{expr}" interpolates str/[]byte/num/bool, {x:.2} real; escape \{; escapes \n\t\r\0\\\"\'\{\}\xHH.
'a' is byte (prints int); text: s[i..i+1] or buf []byte + buf.push(c) ([]byte==str, str(buf)).
str: == != < <= > >= (lex), +/+=, s[i](byte), s[a..b]/s[..b]/s[a..], *s(s[0]), s++, c in "abc"; no neg index.
Ops: */%, +-, <<>>, &, ^, |, cmp (no chain; and / x in a..b), not/and/or (no &&/||/!); a if c else b.
Assign: = += -= *= /= %= |= &= ^= or=; a,b=b,a. x++/x-- stmt; a[i++] only in [...].
Truthy: num!=0, .len>0, ptr/struct!=nil. Ints wrap; int(real); int/int truncates (real(a)/b).

## Control, Fns, Errors & Mem
if c, elif c, else (no else if); block or inline stmt; if x = f().
while c; for; for i in n (0..n); for i in a..b; for v in xs (aliases); for i,v in xs; for k in m; for k,v in m.
match x: pat: stmt; sum Id s: print s; else: default (required on non-sum expr).
Fns: fn add a,b; fn sq x=x*x; fn f a,b=1; typed fn parse(s str) int! (no space before (; ret type needs parens).
Return: ret expr (1 val) or final expr; if/else never yield tail vals (use ret).
Calls: stmts omit parens (print "ok", swap a,b); expr/0-arg f(...). UFCS: x.f(y)==f(x,y), x.f==f(x).
Errors: ?/err->T!; f()?, f() else val|ret|break|continue|err, or f() else\n <stmts> (catches OOB a[i]/a[a..b]/*s); err / err "msg".
Mem/FFI: new T/[n]T, new T in a; scope / scope a frees arena (escape->M1); finally stmt; extern "C" or extern "C" "m"\n fn sqrt(x real) real.

## core/ Prelude
args []str (args[1]=arg1); print(x) (1 arg+\n)
read(p) str!, write(p,parts []str)!, close(fd int); TCP listen/accept/recv/send
int/long/uint/ulong/byte/real(x) cast/parse str (T!, .trim); str(x) str ([]byte/num/bool)
digit/alpha/word(c byte) bool (0-9/A-Za-z/A-Za-z0-9, no _); lower(s) str; upper(b []byte) []byte (in-place, no lit); trim(s) str (' ',\t,\r,\n)
lines(s) []str; split(s,sep) []str (""=ws, no empty; else exact); join(parts []str,sep) str
push(xs,v) (grows []T/[]byte/str, safe on slices); sort(a) asc; sort(a,cmp) (bool a<b or int <0/0/>0); sorted(a) bool; len(x) long; swap(a,b)

## Errors (COD@LIN:COL msg)
S1-S6 char/unterm/indent/syntax/escape/num; B1/B2 OOB; M1 escape; X1 extern; U1-U3 missing/cycle/priv-ambig
E1-E16: 1 undef 2 type 3 count 4 dup 5 kind 6 field 7 nil 8 T! 9 ? 10 op 11 ret 12 match 13 lval 14 break 15 order 16 else

## Example
```ark
type Pair
 k str
 v int
fn cmp a, b = a.v > b.v or (a.v == b.v and a.k < b.k)
m map[str]int
for l in read(args[1])?.lines
 for w in l.trim.lower.split("") m[w] += 1
out []Pair
for k, v in m out.push(Pair{k: k, v: v})
out.sort(cmp)
for p in out print "{p.k}={p.v}"
```
