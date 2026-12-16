use std::env;
use std::fmt::Write as _;
use std::fs;
use std::process;

fn encode(input: &str) -> String {
    let mut out = String::new();
    let mut chars = input.chars();
    let mut prev = match chars.next() {
        Some(c) => c,
        None => return out,
    };
    let mut count: usize = 1;
    for c in chars {
        if c == prev {
            count += 1;
        } else {
            let _ = write!(out, "{}{}", count, prev);
            prev = c;
            count = 1;
        }
    }
    let _ = write!(out, "{}{}", count, prev);
    out
}

fn decode(encoded: &str) -> String {
    let mut out = String::new();
    let mut count: usize = 0;
    for c in encoded.chars() {
        if c.is_ascii_digit() {
            count = count * 10 + (c as usize - '0' as usize);
        } else {
            for _ in 0..count {
                out.push(c);
            }
            count = 0;
        }
    }
    out
}

fn main() {
    let path = match env::args_os().nth(1) {
        Some(p) => p,
        None => {
            eprintln!("Usage: rle <input_file>");
            process::exit(1);
        }
    };

    let content = match fs::read_to_string(&path) {
        Ok(s) => s,
        Err(err) => {
            eprintln!("Error reading {}: {}", path.to_string_lossy(), err);
            process::exit(1);
        }
    };

    let input = content.trim_end_matches(|c| c == '\r' || c == '\n');
    let encoded = encode(input);
    let decoded = decode(&encoded);
    let status = if decoded == input { "OK" } else { "FAIL" };

    println!("{} {} {}", encoded, encoded.len(), status);
}
