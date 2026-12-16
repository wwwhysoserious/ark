fn encode(s str) str
 buf []byte
 i = 0
 while i < s.len
  c = s[i]
  n = 1
  while i + n < s.len and s[i + n] == c n++
  for d in str(n) buf.push(d)
  buf.push(c)
  i += n
 str(buf)

fn decode(s str) str!
 buf []byte
 i = 0
 while i < s.len
  n = 0
  while i < s.len and digit(s[i])
   n = n * 10 + int(s[i] - '0')
   i++
  if i >= s.len or n <= 0 err "bad rle"
  c = s[i]
  i++
  for _ in n buf.push(c)
 str(buf)

if args.len < 2 err "usage: rle <file>"
raw_tot, enc_tot = 0, 0
for l in read(args[1])?.lines
 enc = encode(l)
 dec = decode(enc)?
 raw_tot += int(l.len)
 enc_tot += int(enc.len)
 print "{enc} ok={dec == l}"
print "raw={raw_tot} enc={enc_tot}"
