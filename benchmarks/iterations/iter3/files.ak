use io fs str

fn main(a []str)!
	if a.len < 3
		say("usage: in out")
		err 2
	arena m
		text = read(m, a[1])?
		out = create(a[2])?
		later close(out)
		n = 0
		for line in lines(m, text)
			n++
			write(out, "{n}: {line}\n")?
		say("{n} lines, {text.len} bytes")
