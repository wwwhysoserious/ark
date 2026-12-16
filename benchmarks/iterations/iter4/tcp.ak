fn handle c
	buf [4096]byte
	while n = recv(c, buf)?
		send(c, buf[..n].upper)?

fn main
	port = int(args[1]) else 7878
	s = listen(port)?
	later close(s)
	print("listening on {port}")
	loop
		c = accept(s) else continue
		later close(c)
		handle(c) else continue
