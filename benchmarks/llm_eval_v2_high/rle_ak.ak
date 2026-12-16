fn encode(s str) str
 out = ""
 i long = 0
 while i < s.len
  j = i + 1
  while j < s.len and s[j] == s[i]
   j++
  cnt = j - i
  ch = s[i..i+1]
  out += "{cnt}{ch}"
  i = j
 out

fn decode(s str) str
 buf []byte
 i long = 0
 while i < s.len
  cnt long = 0
  while i < s.len and digit(s[i])
   cnt = cnt * 10 + long(s[i]) - long('0')
   i++
  if i < s.len
   c = s[i]
   while cnt > 0
    buf.push(c)
    cnt--
   i++
 str(buf)

if args.len < 2
 err "missing input file"
orig = read(args[1])?
while orig.len > 0 and (orig[orig.len - 1] == '\r' or orig[orig.len - 1] == '\n')
 orig = orig[..orig.len - 1]
enc = encode(orig)
dec = decode(enc)
status = "OK" if dec == orig else "FAIL"
print "{enc} {enc.len} {status}"
