type Pair
 k str
 v int
fn cmp a, b = a.v > b.v or (a.v == b.v and a.k < b.k)
s = read(args[1])?.lower
m map[str]int
i = 0
n = s.len
while i < n
 while i < n and not word(s[i])
  i++
 if i < n
  j = i
  while j < n and word(s[j])
   j++
  m[s[i..j]] += 1
  i = j
out []Pair
for k, v in m out.push(Pair{k: k, v: v})
out.sort(cmp)
limit = 5 if out.len > 5 else out.len
for idx in limit
 p = out[idx]
 print "{p.k} {p.v}"
