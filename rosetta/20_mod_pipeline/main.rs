use std::env;
use std::fs;

fn clean(s: &str) -> String {
    s.split_whitespace()
        .map(|w| w.to_ascii_lowercase())
        .collect::<Vec<_>>()
        .join(" ")
}

fn main() {
    let args: Vec<String> = env::args().collect();
    if args.len() < 2 {
        eprintln!("usage: pipeline <file>");
        std::process::exit(1);
    }
    let text = fs::read_to_string(&args[1]).expect("read failed");
    println!("== REPORT ==");
    let mut idx = 0usize;
    let mut cleaned = 0usize;
    for raw in text.lines() {
        cleaned += 1;
        let t = clean(raw);
        if t.is_empty() {
            continue;
        }
        idx += 1;
        println!("{}. {}", idx, t);
    }
    println!("-- total: {} --", idx);
    println!("scopes_closed={}", cleaned);
}
