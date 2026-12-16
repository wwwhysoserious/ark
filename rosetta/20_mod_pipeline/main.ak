use norm
use lib/fmt

if args.len < 2 err "usage: pipeline <file>"
ls = read(args[1])?.lines
print fmt.header("REPORT")
idx = 0
cleaned = 0
for raw in ls
 scope
  finally cleaned++
  t = norm.clean(raw)
  if not t continue
  idx++
  print fmt.row(idx, t)
print fmt.footer(idx)
print "scopes_closed={cleaned}"
