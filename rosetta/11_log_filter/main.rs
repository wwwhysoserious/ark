use std::collections::{BTreeMap, HashMap};
use std::env;
use std::fs;

fn rank(lvl: &str) -> u8 {
    match lvl {
        "INFO" => 1,
        "WARN" => 2,
        "ERROR" => 3,
        _ => 0,
    }
}

fn main() {
    let args: Vec<String> = env::args().collect();
    if args.len() < 3 {
        eprintln!("usage: log_filter <file> <level>");
        std::process::exit(1);
    }
    let min_r = rank(&args[2]);
    if min_r == 0 {
        eprintln!("bad level");
        std::process::exit(1);
    }
    let text = fs::read_to_string(&args[1]).expect("read failed");
    let mut by_lvl: HashMap<&str, usize> = HashMap::new();
    let mut by_svc: BTreeMap<String, usize> = BTreeMap::new();
    for raw in text.lines() {
        let l = raw.trim();
        if l.is_empty() {
            continue;
        }
        let parts: Vec<&str> = l.split_whitespace().collect();
        if parts.len() < 4 {
            continue;
        }
        let lvl = parts[1];
        let svc = parts[2];
        let msg = parts[3..].join(" ");
        *by_lvl.entry(lvl).or_insert(0) += 1;
        if rank(lvl) >= min_r {
            println!("[{}] {}: {}", lvl, svc, msg);
            *by_svc.entry(svc.to_string()).or_insert(0) += 1;
        }
    }
    println!(
        "levels: INFO={} WARN={} ERROR={}",
        by_lvl.get("INFO").copied().unwrap_or(0),
        by_lvl.get("WARN").copied().unwrap_or(0),
        by_lvl.get("ERROR").copied().unwrap_or(0)
    );
    let pairs: Vec<String> = by_svc.iter().map(|(k, v)| format!("{}={}", k, v)).collect();
    println!("matched: {}", pairs.join(" "));
}
