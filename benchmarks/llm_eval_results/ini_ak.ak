type Entry
 sec str
 key str
 val str

fn is_ws(c byte) bool
 ret c == ' ' or c == '\t' or c == '\r' or c == '\n'

fn trim_ws(s str) str
 a long = 0
 b = s.len
 while a < b and is_ws(s[a])
  a++
 while b > a and is_ws(s[b - 1])
  b--
 if a == b
  ret ""
 ret s[a..b]

fn find_byte(s str, ch byte) long
 for i in s.len
  if s[i] == ch
   ret i
 ret long(-1)

if args.len < 3
 err "usage: ini <ini-file> <queries-file>"

entries = new [64]Entry
n long = 0
cur_sec = ""

ini_text = read(args[1])?
for raw_line in ini_text.lines
 line = trim_ws(raw_line)
 if line.len == 0
  continue
 if line[0] == '#'
  continue
 if line[0] == '[' and line[line.len - 1] == ']'
  cur_sec = ""
  if line.len > 2
   cur_sec = trim_ws(line[1..line.len - 1])
  continue
 eq = find_byte(line, '=')
 if eq >= 0
  key = ""
  if eq > 0
   key = trim_ws(line[..eq])
  val = ""
  if eq + 1 < line.len
   val = trim_ws(line[eq + 1..])
  found = false
  for i in n
   if entries[i].sec == cur_sec and entries[i].key == key
    entries[i].val = val
    found = true
    break
  if not found
   if n == entries.len
    next = new [entries.len * 2]Entry
    for i in n
     next[i] = entries[i]
    entries = next
   entries[n++] = Entry{sec: cur_sec, key: key, val: val}

q_text = read(args[2])?
for raw_q in q_text.lines
 q = trim_ws(raw_q)
 if q.len == 0
  continue
 dot = find_byte(q, '.')
 if dot < 0
  print "{q}=MISSING"
  continue
 q_sec = ""
 if dot > 0
  q_sec = q[..dot]
 q_key = ""
 if dot + 1 < q.len
  q_key = q[dot + 1..]
 ans = ""
 hit = false
 for i in n
  if entries[i].sec == q_sec and entries[i].key == q_key
   ans = entries[i].val
   hit = true
   break
 if hit
  print "{q}={ans}"
 else
  print "{q}=MISSING"
