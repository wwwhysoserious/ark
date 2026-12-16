type Tok = Id str | Num int | Op str

fn lex s
	out, n = new [s.len]Tok, 0
	while s
		j = 1
		if alpha(s[0])
			while j < s.len and alnum(s[j]) j++
			out[n++] = Id(s[..j])
		else if digit(s[0])
			while j < s.len and digit(s[j]) j++
			out[n++] = Num(int(s[..j])?)
		else if s[0] != ' '
			out[n++] = Op(s[..1])
		s = s[j..]
	out[..n]

for t in lex("let x1 = 42 + y*(7-3)")?
	match t
		Id x -> print "id {x}"
		Num v -> print "num {v}"
		Op c -> print "op {c}"
