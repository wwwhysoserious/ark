fn handle c
	buf [4096]byte
	while n = recv(c, buf)?
		send(c, buf[..n].upper)?

port = int(args[1]) else 7878
s = listen(port)?
finally close(s)
print("listening on {port}")
for
	c = accept(s) else continue
	finally close(c)
	handle(c) else continue
