# listen=TcpListener::bind, accept=incoming/accept, recv=TcpStream::read/recv, send=write_all/send
fn listen(port int) int!  # TCP socket bound to 0.0.0.0:port
fn accept(s int) int!  # next connection
fn recv(c int, b []byte) int!  # read up to b.len bytes, 0 at EOF
fn send(c int, b []byte)!  # write all bytes
