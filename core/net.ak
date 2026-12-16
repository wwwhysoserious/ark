# listen=TcpListener::bind, accept=incoming/accept, recv=TcpStream::read/recv, send=write_all/send
fn listen(port int) int!
fn accept(s int) int!
fn recv(c int, b []byte) int!  # 0 at EOF
fn send(c int, b []byte)!
