if args.len < 3
 err "usage"
cfg map[str]str
sec = ""
for raw in read(args[1])?.lines
 line = raw.trim
 if line.len == 0
  continue
 if line[0] == '#'
  continue
 if line.len >= 2 and line[0] == '[' and line[line.len - 1] == ']'
  sec = line[1..line.len - 1].trim
  continue
 for i in line.len
  if line[i] == '='
   key = ""
   if i > 0
    key = line[..i].trim
   val = ""
   if i + 1 < line.len
    val = line[i + 1..].trim
   full = "{sec}.{key}"
   cfg[full] = val
   break
for raw in read(args[2])?.lines
 q = raw.trim
 if q.len == 0
  continue
 if q in cfg
  v = cfg[q]
  print "{q}={v}"
 else
  print "{q}=MISSING"
