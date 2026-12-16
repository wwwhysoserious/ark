ALPH = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"

fn b64_enc(s str) str
 out []byte
 n = s.len
 i = 0
 while i < n
  a = int(s[i])
  b = int(s[i + 1]) if i + 1 < n else 0
  c = int(s[i + 2]) if i + 2 < n else 0
  v = (a << 16) | (b << 8) | c
  out.push(ALPH[(v >> 18) & 63])
  out.push(ALPH[(v >> 12) & 63])
  out.push(ALPH[(v >> 6) & 63] if i + 1 < n else '=')
  out.push(ALPH[v & 63] if i + 2 < n else '=')
  i += 3
 str(out)

fn b64_val(c byte) int
 if c >= 'A' and c <= 'Z' ret int(c - 'A')
 if c >= 'a' and c <= 'z' ret int(c - 'a') + 26
 if c >= '0' and c <= '9' ret int(c - '0') + 52
 if c == '+' ret 62
 if c == '/' ret 63
 -1

fn b64_dec(s str) str!
 if s.len % 4 != 0 err "bad len"
 out []byte
 i = 0
 while i < s.len
  v0 = b64_val(s[i])
  v1 = b64_val(s[i + 1])
  if v0 < 0 or v1 < 0 err "bad char"
  p2 = s[i + 2] == '='
  p3 = s[i + 3] == '='
  v2 = 0 if p2 else b64_val(s[i + 2])
  v3 = 0 if p3 else b64_val(s[i + 3])
  if v2 < 0 or v3 < 0 err "bad char"
  v = (v0 << 18) | (v1 << 12) | (v2 << 6) | v3
  out.push(byte((v >> 16) & 255))
  if not p2 out.push(byte((v >> 8) & 255))
  if not p3 out.push(byte(v & 255))
  i += 4
 str(out)

if args.len < 2 err "usage: base64 <file>"
all_ok = true
cnt = 0
for l in read(args[1])?.lines
 enc = b64_enc(l)
 dec = b64_dec(enc)?
 ok = dec == l
 if not ok all_ok = false
 cnt++
 print "{enc} ok={ok}"
print "lines={cnt} all_ok={all_ok}"
