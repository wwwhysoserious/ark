if args.len < 2 err "usage: csv_agg <file>"
sums map[str]real
cnts map[str]int
ls = read(args[1])?.lines
tot_sum, tot_cnt = 0.0, 0
for i in 1..ls.len
 l = ls[i].trim
 if not l continue
 cols = l.split(",")
 if cols.len < 3 err "bad row"
 cat = cols[1].trim
 amt = real(cols[2].trim)?
 sums[cat] += amt
 cnts[cat] += 1
 tot_sum += amt
 tot_cnt++
cats = [k for k in sums]
cats.sort()
for c in cats
 s = sums[c]
 n = cnts[c]
 print "{c}: count={n} sum={s:.2} avg={s / real(n):.2}"
print "TOTAL: count={tot_cnt} sum={tot_sum:.2}"
