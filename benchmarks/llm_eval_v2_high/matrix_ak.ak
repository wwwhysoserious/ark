if args.len < 2
 err "missing input file"
ls = read(args[1])?.lines
if ls.len < 1
 err "empty input"
n = long(ls[0].trim)?
if n < 1 or n > 64
 err "invalid N"
if ls.len < n + 1
 err "unexpected EOF"
sz = n * n
m = new [sz]long
for i in n
 row = ls[i + 1].trim.split("")
 if row.len < n
  err "invalid row"
 for j in n
  m[i * n + j] = long(row[j])?
p = new [sz]long
for i in n
 for j in n
  acc long = 0
  for k in n
   acc += m[i * n + k] * m[k * n + j]
  p[i * n + j] = acc
trace long = 0
for i in n
 trace += p[i * n + i]
for i in n
 parts []str
 for j in n
  parts.push(str(p[i * n + j]))
 print join(parts, " ")
print "trace={trace}"
