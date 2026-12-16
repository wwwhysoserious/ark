fn hash_bytes(s str) ulong
 h ulong = 2166136261
 for i in s.len
  h ^= ulong(s[i])
  h *= 1099511628211
 ret h

fn better(w1 str, c1 long, w2 str, c2 long) bool
 if c1 != c2 ret c1 > c2
 ret w1 < w2

if args.len < 2 err "usage: wordfreq <file>"
raw = read(args[1])?
if raw.len == 0 ret 0

buf = new [raw.len]byte
cap long = 1024
keys = new [cap]str
counts = new [cap]long
n_distinct long = 0

start long = 0
in_word = false
for i in raw.len + 1
 is_w = false
 if i < raw.len
  ch = raw[i]
  if word(ch)
   is_w = true
   if ch >= 'A' and ch <= 'Z'
    ch += 'a' - 'A'
   buf[i] = ch
   if not in_word
    start = i
    in_word = true
 if in_word and not is_w
  w = buf[start..i]
  in_word = false
  if (n_distinct + 1) * 2 >= cap
   new_cap = cap * 2
   new_keys = new [new_cap]str
   new_counts = new [new_cap]long
   mask = ulong(new_cap - 1)
   for j in cap
    if keys[j]
     idx = long(hash_bytes(keys[j]) & mask)
     while new_keys[idx]
      idx++
      if idx == new_cap idx = 0
     new_keys[idx] = keys[j]
     new_counts[idx] = counts[j]
   keys = new_keys
   counts = new_counts
   cap = new_cap
  mask = ulong(cap - 1)
  idx = long(hash_bytes(w) & mask)
  found = false
  while keys[idx]
   if keys[idx] == w
    counts[idx]++
    found = true
    break
   idx++
   if idx == cap idx = 0
  if not found
   keys[idx] = w
   counts[idx] = 1
   n_distinct++

top_w = new [5]str
top_c = new [5]long
top_n long = 0
for i in cap
 if keys[i]
  w = keys[i]
  cnt = counts[i]
  if top_n < 5
   top_w[top_n] = w
   top_c[top_n] = cnt
   top_n++
  elif better(w, cnt, top_w[4], top_c[4])
   top_w[4] = w
   top_c[4] = cnt
  else
   continue
  j = top_n - 1
  while j > 0
   if not better(top_w[j], top_c[j], top_w[j - 1], top_c[j - 1]) break
   swap top_w[j], top_w[j - 1]
   swap top_c[j], top_c[j - 1]
   j--

for i in top_n
 print "{top_w[i]} {top_c[i]}"
