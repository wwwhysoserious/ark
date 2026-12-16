s str

fn atom
	if s[0] == '('
		s++
		v = expr()
		s++
		ret v
	v = 0
	while s and digit(s[0])
		v = v * 10 + s[0] - '0'
		s++
	v

fn expr min = 1
	v = atom()
	loop
		c = s[0] else 0
		p = if c in "+-" then 1 else if c in "*/" then 2 else 0
		if p < min
			ret v
		s++
		r = expr(p + 1)
		v = match c
			'+' -> v + r
			'-' -> v - r
			'*' -> v * r
			else -> v / r

fn main
	for e in ["1+2*3", "(1+2)*3", "10/(5-3)*4", "2*(3+4)*5-6"]
		s = e
		print("{e} = {expr()}")
