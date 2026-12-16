use std::collections::HashMap;
use std::env;
use std::fs;

fn main() {
    let args: Vec<String> = env::args().collect();
    if args.len() < 2 {
        eprintln!("usage: wordfreq <file>");
        std::process::exit(1);
    }
    let txt = fs::read_to_string(&args[1]).expect("read failed").to_ascii_lowercase();
    let bs = txt.as_bytes();
    let mut map: HashMap<&str, usize> = HashMap::new();
    let mut total = 0usize;
    let mut i = 0;
    while i < bs.len() {
        while i < bs.len() && !bs[i].is_ascii_alphanumeric() {
            i += 1;
        }
        let st = i;
        while i < bs.len() && bs[i].is_ascii_alphanumeric() {
            i += 1;
        }
        if i > st {
            *map.entry(&txt[st..i]).or_insert(0) += 1;
            total += 1;
        }
    }
    let mut items: Vec<(&str, usize)> = map.into_iter().collect();
    items.sort_by(|a, b| b.1.cmp(&a.1).then_with(|| a.0.cmp(b.0)));
    println!("total={} unique={}", total, items.len());
    for (w, n) in items.iter().take(5) {
        println!("{}: {}", w, n);
    }
}
