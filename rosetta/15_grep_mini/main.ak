fn contains(hay str, pat str) bool
 if pat.len == 0 ret true
 if pat.len > hay.len ret false
 lim = hay.len - pat.len + 1
 for i in lim
  if hay[i..i + pat.len] == pat ret true
 false

if args.len < 3 err "usage: grep <file> <pattern>"
pat = args[2].lower
matches = 0
for i, line in read(args[1])?.lines
 if contains(line.lower, pat)
  print "{i + 1}:{line}"
  matches++
print "matches={matches}"
