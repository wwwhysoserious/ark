# Splits one CSV line in place. Handles "quoted, fields" and "" escapes.
fn split s, f
	n, o, b, q, e = 0, 0, 0, false, false
	for c in s
		if c == '"'
			if e
				s[o++] = c
			e = q
			q = not q
		else if c == ',' and not q
			f[n++] = s[b..o]
			b = o
			e = false
		else
			s[o++] = c
			e = false
	f[n] = s[b..o]
	n + 1

fn main
	rows, sum, f = 0, 0.0, new [16]str
	for line in read(args[1] else "data.csv")?.lines
		if split(line, f) > 1
			rows++
			sum += real(f[1]) else 0
	print("rows={rows} sum={sum:.2}")
