type Val = Str str | Num long | Bool bool

s str

fn skip
 while s and (*s == ' ' or *s == '\t' or *s == '\r' or *s == '\n') s++

fn eat c
 skip()
 if not s or *s != c err "unexpected"
 s++

fn parse_str() str!
 eat('"')?
 buf []byte
 while s and *s != '"'
  if *s == '\\'
   s++
   if not s err "bad escape"
  buf.push(*s)
  s++
 eat('"')?
 str(buf)

fn parse_val() Val!
 skip()
 if not s err "eof"
 c = *s
 if c == '"' ret Str(parse_str()?)
 if c == '-' or digit(c)
  neg = c == '-'
  if neg s++
  if not s or not digit(*s) err "bad num"
  v = long(0)
  while s and digit(*s)
   v = v * 10 + long(*s - '0')
   s++
  ret Num(-v if neg else v)
 if s.len >= 4 and s[..4] == "true"
  s = s[4..]
  ret Bool(true)
 if s.len >= 5 and s[..5] == "false"
  s = s[5..]
  ret Bool(false)
 err "bad val"

if args.len < 3 err "usage: json_kv <file> <key>..."
s = read(args[1])?
obj map[str]Val
eat('{')?
skip()
if s and *s != '}'
 for
  k = parse_str()?
  eat(':')?
  obj[k] = parse_val()?
  skip()
  if not s or *s != ',' break
  s++
eat('}')?
for i in 2..args.len
 q = args[i]
 if not (q in obj)
  print "{q}: <missing>"
  continue
 match obj[q]
  Str v: print "{q}: str={v}"
  Num n: print "{q}: num={n}"
  Bool b: print "{q}: bool={b}"
