ls = read(args[1])?.lines
n = int(ls[0].trim)?
m = new [n * n]long
for i in n
 toks = ls[i + 1].trim.split("")
 for j in n
  m[i * n + j] = long(toks[j])?
trace long = 0
for i in n
 parts []str
 for j in n
  s long = 0
  for k in n
   s += m[i * n + k] * m[k * n + j]
  if i == j
   trace += s
  parts.push(str(s))
 print parts.join(" ")
print "trace={trace}"
