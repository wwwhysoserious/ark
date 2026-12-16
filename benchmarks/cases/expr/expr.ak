s str

fn atom
 if *s == '('
  s++
  v = expr()
  s++
  ret v
 v = 0
 while s and digit(*s)
  v = v * 10 + *s - '0'
  s++
 v

fn expr min = 1
 v = atom()
 for
  c = *s else 0
  p = 1 if c in "+-" else 2 if c in "*/" else 0
  if p < min ret v
  s++
  r = expr(p + 1)
  v = match c
   '+': v + r
   '-': v - r
   '*': v * r
   else: v / r

for e in ["1+2*3", "(1+2)*3", "10/(5-3)*4", "2*(3+4)*5-6"]
 s = e
 print "{e} = {expr()}"
