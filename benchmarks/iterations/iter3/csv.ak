use io fs str

# Splits one CSV line in place. Handles "quoted, fields" and "" escapes.
fn split(s []byte, f []str) int
	n = 0
	o = 0
	b = 0
	q = false
	i = 0
	while i < s.len
		c = s[i]
		if c == '"' and q and i + 1 < s.len and s[i + 1] == '"'
			s[o] = c
			o++
			i++
		else if c == '"'
			q = not q
		else if c == ',' and not q
			f[n] = s[b..o]
			n++
			b = o
		else
			s[o] = c
			o++
		i++
	f[n] = s[b..o]
	ret n + 1

fn main(a []str)!
	path = if a.len > 1 then a[1] else "data.csv"
	arena m
		text = read(m, path)?
		f = new [16]str in m
		rows = 0
		sum = 0.0
		for line in lines(m, text)
			n = split(line, f)
			if n < 2
				continue
			rows++
			sum += num(f[1])
		say("rows={rows} sum={sum:.2}")
