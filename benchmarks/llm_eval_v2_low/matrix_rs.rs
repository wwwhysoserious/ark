use std::env;
use std::fs;
use std::io::{self, BufWriter, Write};

fn main() {
    let path = env::args().nth(1).expect("Usage: prog <input_file>");
    let content = fs::read_to_string(&path).expect("Failed to read input file");
    let mut iter = content.split_whitespace();

    let n: usize = iter
        .next()
        .expect("Missing matrix size N")
        .parse()
        .expect("Invalid matrix size N");

    let mut m = Vec::with_capacity(n * n);
    for _ in 0..(n * n) {
        let val: i64 = iter
            .next()
            .expect("Insufficient matrix elements")
            .parse()
            .expect("Invalid integer element");
        m.push(val);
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

    let trace: i64 = (0..n).map(|i| p[i * n + i]).sum();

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
}
