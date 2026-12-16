if args.len < 3 err "usage: diff_lines <a> <b>"
ma map[str]int
mb map[str]int
for l in read(args[1])?.lines
 if l ma[l] = 1
for l in read(args[2])?.lines
 if l mb[l] = 1

only_a []str
only_b []str
common []str
for k in ma
 if k in mb common.push(k)
 else only_a.push(k)
for k in mb
 if not (k in ma) only_b.push(k)

only_a.sort()
only_b.sort()
common.sort()

for s in only_a print "- {s}"
for s in only_b print "+ {s}"
for s in common print "= {s}"
print "only_a={only_a.len} only_b={only_b.len} common={common.len}"
print "shared: {common.join(", ")}"
