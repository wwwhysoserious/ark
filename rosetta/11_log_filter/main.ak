fn rank(lvl str) int
 if lvl == "INFO" ret 1
 if lvl == "WARN" ret 2
 if lvl == "ERROR" ret 3
 0

if args.len < 3 err "usage: log_filter <file> <level>"
min_r = rank(args[2])
if min_r == 0 err "bad level"
by_lvl map[str]int
by_svc map[str]int
for raw in read(args[1])?.lines
 l = raw.trim
 if not l continue
 parts = l.split("")
 if parts.len < 4 continue
 lvl = parts[1]
 svc = parts[2]
 msg = parts[3..].join(" ")
 by_lvl[lvl] += 1
 if rank(lvl) >= min_r
  print "[{lvl}] {svc}: {msg}"
  by_svc[svc] += 1
print "levels: INFO={by_lvl["INFO"]} WARN={by_lvl["WARN"]} ERROR={by_lvl["ERROR"]}"
svcs = [k for k in by_svc]
svcs.sort()
pairs = ["{s}={by_svc[s]}" for s in svcs]
print "matched: {pairs.join(" ")}"
