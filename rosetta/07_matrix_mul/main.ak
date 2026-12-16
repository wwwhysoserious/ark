if args.len < 2 err "usage: matmul <file>"
toks = read(args[1])?.split("")
if toks.len < 1 err "empty input"
n = int(toks[0])?
nn = n * n
if toks.len < 1 + 2 * nn err "short matrix"
a = new [nn]long
b = new [nn]long
for i in nn
 a[i] = long(toks[1 + i])?
 b[i] = long(toks[1 + nn + i])?
c = new [nn]long
for i in n
 for k in n
  aik = a[i * n + k]
  for j in n
   c[i * n + j] += aik * b[k * n + j]
trace = long(0)
for i in n
 row = [str(c[i * n + j]) for j in n]
 print row.join(" ")
 trace += c[i * n + i]
print "trace={trace}"
