type Pair
 k str
 v int
fn cmp a, b = a.v > b.v or (a.v == b.v and a.k < b.k)
if args.len < 2
 err "usage"
s = read(args[1])?.lower
m map[str]int
start long = -1
for i in s.len
 if word(s[i])
  if start < 0
   start = i
 else
  if start >= 0
   m[s[start..i]] += 1
   start = -1
if start >= 0
 m[s[start..]] += 1
out []Pair
for k, v in m
 out.push(Pair{k: k, v: v})
out.sort(cmp)
for idx, p in out
 if idx >= 5
  break
 print "{p.k} {p.v}"
