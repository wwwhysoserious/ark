# Splits one CSV line in place. Handles "quoted, fields" and "" escapes.
fn split s, f
	n, o, b, q, e int
	for c in s
		if c == '"'
			if e s[o++] = c
			e = q
			q = not q
		else if c == ',' and not q
			f[n++] = s[b..o]
			b = o
			e = 0
		else
			s[o++] = c
			e = 0
	f[n] = s[b..o]
	n + 1

rows, sum, f = 0, 0.0, new [1024]str
for line in read(args[1] else "data.csv")?.lines
	if split(line, f) < 2 continue
	rows++
	sum += real(f[1]) else 0
print "rows={rows} sum={sum:.2}"
