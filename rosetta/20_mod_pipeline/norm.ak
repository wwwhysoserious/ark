fn clean(s str) str
 parts = s.trim.lower.split("")
 parts.join(" ")

fn reverse_unused(s str) str
 buf []byte
 i = s.len - 1
 while i >= 0
  buf.push(s[i])
  i--
 str(buf)
