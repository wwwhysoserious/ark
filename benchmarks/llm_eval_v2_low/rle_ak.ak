s = read(args[1])?.trim
enc = ""
i long = 0
while i < s.len
 c = s[i]
 j = i + 1
 while j < s.len and s[j] == c
  j += 1
 enc += "{j - i}{s[i..i+1]}"
 i = j
dec []byte
i = 0
while i < enc.len
 n = 0
 while i < enc.len and digit(enc[i])
  n = n * 10 + int(enc[i] - '0')
  i += 1
 if i < enc.len
  ch = enc[i]
  i += 1
  for k in n
   dec.push(ch)
status = "OK" if str(dec) == s else "FAIL"
print "{enc} {enc.len} {status}"
