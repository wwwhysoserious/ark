use std::env;
use std::fs;
use std::process;

fn rle_encode(input: &str) -> String {
    let bytes = input.as_bytes();
    if bytes.is_empty() {
        return String::new();
    }

    let mut out = String::new();
    let mut prev = bytes[0];
    let mut count: usize = 1;

    for &b in &bytes[1..] {
        if b == prev {
            count += 1;
        } else {
            out.push_str(&count.to_string());
            out.push(prev as char);
            prev = b;
            count = 1;
        }
    }
    out.push_str(&count.to_string());
    out.push(prev as char);
    out
}

fn rle_decode(encoded: &str) -> String {
    let mut out = String::new();
    let mut count: usize = 0;

    for &b in encoded.as_bytes() {
        if b.is_ascii_digit() {
            count = count * 10 + (b - b'0') as usize;
        } else {
            for _ in 0..count {
                out.push(b as char);
            }
            count = 0;
        }
    }
    out
}

fn main() {
    let args: Vec<String> = env::args().collect();
    if args.len() < 2 {
        eprintln!("Usage: {} <input_file>", args[0]);
        process::exit(1);
    }

    let content = fs::read_to_string(&args[1]).unwrap_or_else(|e| {
        eprintln!("Error reading {}: {}", args[1], e);
        process::exit(1);
    });

    let input = content.trim_end_matches(&['\r', '\n'][..]);
    let encoded = rle_encode(input);
    let decoded = rle_decode(&encoded);
    let status = if decoded == input { "OK" } else { "FAIL" };

    println!("{} {} {}", encoded, encoded.len(), status);
}
