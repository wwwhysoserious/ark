use std::io::{Read, Write};
use std::net::{TcpListener, TcpStream};

fn handle(mut c: TcpStream) -> std::io::Result<()> {
    let mut buf = [0u8; 4096];
    loop {
        let n = c.read(&mut buf)?;
        if n == 0 {
            return Ok(());
        }
        buf[..n].make_ascii_uppercase();
        c.write_all(&buf[..n])?;
    }
}

fn main() -> std::io::Result<()> {
    let port: u16 = std::env::args().nth(1).and_then(|a| a.parse().ok()).unwrap_or(7878);
    let s = TcpListener::bind(("0.0.0.0", port))?;
    println!("listening on {port}");
    for c in s.incoming() {
        match c {
            Ok(c) => {
                if let Err(e) = handle(c) {
                    eprintln!("conn: {e}");
                }
            }
            Err(e) => eprintln!("accept: {e}"),
        }
    }
    Ok(())
}
