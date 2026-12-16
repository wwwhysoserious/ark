use std::io::{Read, Write};
use std::net::{TcpListener, TcpStream};

fn handle(mut c: TcpStream) -> std::io::Result<()> {
    let mut buf = [0; 4096];
    while let n @ 1.. = c.read(&mut buf)? {
        c.write_all(&buf[..n].to_ascii_uppercase())?;
    }
    Ok(())
}

fn main() -> std::io::Result<()> {
    let port: u16 = std::env::args().nth(1).and_then(|a| a.parse().ok()).unwrap_or(7878);
    println!("listening on {port}");
    for c in TcpListener::bind(("0.0.0.0", port))?.incoming().flatten() {
        let _ = handle(c);
    }
    Ok(())
}
