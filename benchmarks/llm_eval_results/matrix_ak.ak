fn is_ws(c byte) bool
 ret c == ' ' or c == '\t' or c == '\r' or c == '\n'

if args.len < 2
 err "usage: matrix <file>"

txt = read(args[1])?
n long = 0
total long = 0
count long = 0
m = new [4096]long
pos long = 0
slen = txt.len
have_n = false

while not have_n or count < total
 while pos < slen and is_ws(txt[pos])
  pos++
 if pos >= slen
  err "unexpected EOF"
 start = pos
 while pos < slen and not is_ws(txt[pos])
  pos++
 val = long(txt[start..pos])?
 if not have_n
  if val < 1 or val > 64
   err "invalid N"
  n = val
  total = n * n
  have_n = true
 else
  m[count++] = val

p = new [total]long
trace long = 0
for i in n
 for j in n
  sum long = 0
  for k in n
   sum += m[i * n + k] * m[k * n + j]
  p[i * n + j] = sum
  if i == j
   trace += sum

for i in n
 line = ""
 for j in n
  if j > 0
   line += " "
  line += "{p[i * n + j]}"
 print line
print "trace={trace}"
