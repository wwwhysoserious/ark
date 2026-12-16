fn find_eq(s str) long
 for i in s.len
  if s[i] == '=' ret i
 -1

if args.len < 3 err "usage: ini <file> <key>..."
cfg map[str]str
sec = ""
for raw in read(args[1])?.lines
 l = raw.trim
 if not l or l[0] == '#' or l[0] == ';' continue
 if l[0] == '[' and l[l.len - 1] == ']'
  sec = l[1..l.len - 1].trim
  continue
 eq = find_eq(l)
 if eq < 0 continue
 k = l[..eq].trim
 v = l[eq + 1..].trim
 full = "{sec}.{k}" if sec else k
 cfg[full] = v
for i in 2..args.len
 q = args[i]
 if q in cfg print "{q}={cfg[q]}"
 else print "{q}=<missing>"
