fn encode(s str) str
 if s.len == 0 ret ""
 buf = new [s.len * 2]byte
 out long = 0
 i long = 0
 while i < s.len
  ch = s[i]
  j = i + 1
  while j < s.len and s[j] == ch
   j++
  v = j - i
  start = out
  while v > 0
   buf[out++] = '0' + byte(v % 10)
   v /= 10
  l, r = start, out - 1
  while l < r
   swap buf[l], buf[r]
   l++
   r--
  buf[out++] = ch
  i = j
 ret "{buf[..out]}"

fn decode(s str) str!
 if s.len == 0 ret ""
 total long = 0
 cnt long = 0
 i long = 0
 while i < s.len
  if not digit(s[i]) err "invalid rle"
  cnt = 0
  while i < s.len and digit(s[i])
   cnt = cnt * 10 + long(s[i] - '0')
   i++
  if i >= s.len err "invalid rle"
  i++
  total += cnt
 if total == 0 ret ""
 buf = new [total]byte
 out long = 0
 i = 0
 while i < s.len
  cnt = 0
  while i < s.len and digit(s[i])
   cnt = cnt * 10 + long(s[i] - '0')
   i++
  ch = s[i]
  i++
  while cnt > 0
   buf[out++] = ch
   cnt--
 ret "{buf}"

if args.len < 2 err "usage: rle <file>"
raw = read(args[1])?
n = raw.len
while n > 0 and (raw[n - 1] == '\r' or raw[n - 1] == '\n')
 n--
orig = raw[..n]
enc = encode(orig)
dec = decode(enc)?
status = "OK" if dec == orig else "FAIL"
print "{enc} {enc.len} {status}"
