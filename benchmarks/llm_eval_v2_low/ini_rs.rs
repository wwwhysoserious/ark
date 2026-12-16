use std::collections::HashMap;
use std::env;
use std::fs;
use std::io::{self, BufWriter, Write};
use std::process;

fn trim_ascii(s: &str) -> &str {
    s.trim_matches(|c| matches!(c, ' ' | '\t' | '\r' | '\n'))
}

fn main() {
    let args: Vec<String> = env::args().collect();
    if args.len() < 3 {
        eprintln!("Usage: {} <ini_file> <queries_file>", args[0]);
        process::exit(1);
    }

    let ini_content = fs::read_to_string(&args[1]).unwrap_or_else(|e| {
        eprintln!("Error reading {}: {}", args[1], e);
        process::exit(1);
    });
    let queries_content = fs::read_to_string(&args[2]).unwrap_or_else(|e| {
        eprintln!("Error reading {}: {}", args[2], e);
        process::exit(1);
    });

    let mut map: HashMap<(String, String), String> = HashMap::new();
    let mut current_section = String::new();

    for raw_line in ini_content.lines() {
        let line = trim_ascii(raw_line);
        if line.is_empty() || line.starts_with('#') {
            continue;
        }
        if line.starts_with('[') && line.ends_with(']') {
            current_section = trim_ascii(&line[1..line.len() - 1]).to_string();
        } else if let Some((k, v)) = line.split_once('=') {
            let key = trim_ascii(k).to_string();
            let val = trim_ascii(v).to_string();
            map.insert((current_section.clone(), key), val);
        }
    }

    let stdout = io::stdout();
    let mut out = BufWriter::new(stdout.lock());

    for raw_line in queries_content.lines() {
        let query = trim_ascii(raw_line);
        if query.is_empty() {
            continue;
        }
        if let Some((sec, key)) = query.split_once('.') {
            if let Some(val) = map.get(&(sec.to_string(), key.to_string())) {
                writeln!(out, "{}={}", query, val).unwrap();
                continue;
            }
        }
        writeln!(out, "{}=MISSING", query).unwrap();
    }
}
