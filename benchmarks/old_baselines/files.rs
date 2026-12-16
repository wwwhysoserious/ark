use std::io::Write;
use std::{env, fs, io, process};

fn run(src: &str, dst: &str) -> io::Result<()> {
    let text = fs::read_to_string(src)?;
    let mut out = io::BufWriter::new(fs::File::create(dst)?);
    let mut n = 0;
    for line in text.lines() {
        n += 1;
        writeln!(out, "{n}: {line}")?;
    }
    out.flush()?;
    println!("{n} lines, {} bytes", text.len());
    Ok(())
}

fn main() {
    let a: Vec<String> = env::args().collect();
    if a.len() < 3 {
        eprintln!("usage: {} in out", a[0]);
        process::exit(2);
    }
    if let Err(e) = run(&a[1], &a[2]) {
        eprintln!("{e}");
        process::exit(1);
    }
}
