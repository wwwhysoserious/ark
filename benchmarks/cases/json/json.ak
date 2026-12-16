s str
n, sum = 0, 0

fn peek
 s = s.trim
 *s else 0

fn eat c
 if peek() != c err
 s++

fn string
 eat('"')?
 while s and *s != '"' s++
 eat('"')

fn value
 c = peek()
 n++
 if c in "[\{"
  s++
  stop = ']' if c == '[' else '}'
  if peek() != stop
   for
    if c == '{'
     string()?
     eat(':')?
    value()?
    if peek() != ',' break
    s++
  eat(stop)
 elif c == '"'
  string()
 elif c == '-' or digit(c)
  neg = c == '-'
  if neg s++
  v = 0
  while s and digit(*s)
   v = v * 10 + *s - '0'
   s++
  sum += -v if neg else v
 elif alpha(c)
  while s and alpha(*s) s++
 else
  err

for d in ["\{\"a\": [1, 2, \{\"b\": null}], \"c\": \"x\", \"d\": -4, \"e\": true}", "[1, 2,"]
 s, n, sum = d, 0, 0
 value() else
  print "invalid"
  continue
 print "values={n} sum={sum}"
