use std::collections::HashMap;
use std::env;
use std::fs::File;
use std::io::Read;
use std::mem;

fn main() {
    let path = env::args_os().nth(1).expect("usage: wordfreq <file>");
    let mut file = File::open(path).expect("failed to open input file");

    let mut counts: HashMap<Vec<u8>, u64> = HashMap::new();
    let mut word: Vec<u8> = Vec::new();
    let mut buf = [0u8; 65536];

    loop {
        let n = file.read(&mut buf).expect("failed to read input file");
        if n == 0 {
            break;
        }
        for &b in &buf[..n] {
            if b.is_ascii_alphanumeric() {
                word.push(b.to_ascii_lowercase());
            } else if !word.is_empty() {
                if let Some(c) = counts.get_mut(&word) {
                    *c += 1;
                    word.clear();
                } else {
                    counts.insert(mem::take(&mut word), 1);
                }
            }
        }
    }

    if !word.is_empty() {
        *counts.entry(word).or_insert(0) += 1;
    }

    let mut entries: Vec<(Vec<u8>, u64)> = counts.into_iter().collect();
    entries.sort_unstable_by(|a, b| b.1.cmp(&a.1).then_with(|| a.0.cmp(&b.0)));

    for (w, count) in entries.iter().take(5) {
        let s = std::str::from_utf8(w).unwrap();
        println!("{} {}", s, count);
    }
}
