type Word
 w str
 n int

fn by_freq a, b = a.n > b.n or (a.n == b.n and a.w < b.w)

if args.len < 2 err "usage: wordfreq <file>"
txt = read(args[1])?.lower
m map[str]int
total = 0
i = 0
while i < txt.len
 while i < txt.len and not word(txt[i]) i++
 st = i
 while i < txt.len and word(txt[i]) i++
 if i > st
  m[txt[st..i]] += 1
  total++
items []Word
for k, v in m items.push(Word{w: k, n: v})
items.sort(by_freq)
print "total={total} unique={items.len}"
lim = 5 if items.len > 5 else int(items.len)
for j in lim print "{items[j].w}: {items[j].n}"
