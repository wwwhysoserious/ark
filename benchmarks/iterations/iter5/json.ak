s str
n, sum = 0, 0

fn peek
	s = s.trim
	s[0] else 0

fn eat c
	if peek() != c err 1
	s++

fn string
	eat('"')?
	while s and s[0] != '"'
		s++
	eat('"')

fn value
	c = peek()
	n++
	if c in "[{"
		s++
		stop = ']' if c == '[' else '}'
		if peek() != stop
			for
				if c == '{'
					string()?
					eat(':')?
				value()?
				if peek() != ',' break
				s++
		eat(stop)
	else if c == '"'
		string()
	else if c == '-' or digit(c)
		neg = c == '-'
		if neg s++
		v = 0
		while s and digit(s[0])
			v = v * 10 + s[0] - '0'
			s++
		sum += -v if neg else v
	else if alpha(c)
		while s and alpha(s[0])
			s++
	else
		err 1

for d in ["{\"a\": [1, 2, {\"b\": null}], \"c\": \"x\", \"d\": -4, \"e\": true}", "[1, 2,"]
	s, n, sum = d, 0, 0
	value() else
		print("invalid")
		continue
	print("values={n} sum={sum}")
