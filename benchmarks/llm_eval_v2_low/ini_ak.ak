m map[str]str
sec = ""
for raw in read(args[1])?.lines
 s = raw.trim
 if s.len == 0 or s[0] == '#'
  continue
 if s.len >= 2 and s[0] == '[' and s[s.len - 1] == ']'
  sec = s[1..s.len - 1].trim
  continue
 for i in s.len
  if s[i] == '='
   k = s[..i].trim
   v = s[i + 1..].trim
   m["{sec}.{k}"] = v
   break

for raw in read(args[2])?.lines
 q = raw.trim
 if q.len == 0
  continue
 if q in m
  print "{q}={m[q]}"
 else
  print "{q}=MISSING"
