use std::collections::HashMap;
use std::env;
use std::fs;

fn main() {
    let args: Vec<String> = env::args().collect();
    if args.len() < 3 {
        eprintln!("usage: ini <file> <key>...");
        std::process::exit(1);
    }
    let text = fs::read_to_string(&args[1]).expect("read failed");
    let mut cfg: HashMap<String, String> = HashMap::new();
    let mut sec = String::new();
    for raw in text.lines() {
        let l = raw.trim();
        if l.is_empty() || l.starts_with('#') || l.starts_with(';') {
            continue;
        }
        if l.starts_with('[') && l.ends_with(']') {
            sec = l[1..l.len() - 1].trim().to_string();
            continue;
        }
        if let Some((k, v)) = l.split_once('=') {
            let k = k.trim();
            let v = v.trim();
            let full = if sec.is_empty() { k.to_string() } else { format!("{}.{}", sec, k) };
            cfg.insert(full, v.to_string());
        }
    }
    for q in &args[2..] {
        match cfg.get(q) {
            Some(v) => println!("{}={}", q, v),
            None => println!("{}=<missing>", q),
        }
    }
}
