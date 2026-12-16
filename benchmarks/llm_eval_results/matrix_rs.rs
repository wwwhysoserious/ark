use std::env;
use std::fs;
use std::io::{self, BufWriter, Write};
use std::process;

fn main() {
    let path = match env::args().nth(1) {
        Some(p) => p,
        None => {
            eprintln!("Usage: prog <input_file>");
            process::exit(1);
        }
    };

    let content = match fs::read_to_string(&path) {
        Ok(c) => c,
        Err(e) => {
            eprintln!("Failed to read {}: {}", path, e);
            process::exit(1);
        }
    };

    let mut tokens = content.split_whitespace();
    let n: usize = match tokens.next().and_then(|s| s.parse().ok()) {
        Some(v) if v >= 1 && v <= 64 => v,
        _ => {
            eprintln!("Invalid matrix dimension N");
            process::exit(1);
        }
    };

    let mut m = Vec::with_capacity(n * n);
    for _ in 0..(n * n) {
        match tokens.next().and_then(|s| s.parse::<i64>().ok()) {
            Some(val) => m.push(val),
            None => {
                eprintln!("Invalid or insufficient matrix elements");
                process::exit(1);
            }
        }
    }

    let mut p = vec![0i64; n * n];
    for i in 0..n {
        for k in 0..n {
            let mik = m[i * n + k];
            for j in 0..n {
                p[i * n + j] += mik * m[k * n + j];
            }
        }
    }

    let mut trace: i64 = 0;
    for i in 0..n {
        trace += p[i * n + i];
    }

    let stdout = io::stdout();
    let mut out = BufWriter::new(stdout.lock());
    for i in 0..n {
        for j in 0..n {
            if j > 0 {
                write!(out, " ").unwrap();
            }
            write!(out, "{}", p[i * n + j]).unwrap();
        }
        writeln!(out).unwrap();
    }
    writeln!(out, "trace={}", trace).unwrap();
    out.flush().unwrap();
}
