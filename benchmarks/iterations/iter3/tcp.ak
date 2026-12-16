use io net str

fn handle(c int)!
	buf [4096]byte
	loop
		n = recv(c, buf)?
		if n == 0
			ret
		upper(buf[..n])
		send(c, buf[..n])?

fn main(a []str)!
	port = if a.len > 1 then int(num(a[1])) else 7878
	s = listen(port)?
	later close(s)
	say("listening on {port}")
	loop
		c = accept(s) else continue
		later close(c)
		handle(c) else say("conn failed")
