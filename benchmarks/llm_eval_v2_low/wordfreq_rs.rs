use std::collections::HashMap;
use std::env;
use std::fs;
use std::process;

fn main() {
    let path = match env::args().nth(1) {
        Some(p) => p,
        None => process::exit(1),
    };

    let data = match fs::read(&path) {
        Ok(d) => d,
        Err(_) => process::exit(1),
    };

    let mut counts: HashMap<Vec<u8>, usize> = HashMap::new();
    let mut current = Vec::new();

    for &b in &data {
        if b.is_ascii_alphanumeric() {
            current.push(b.to_ascii_lowercase());
        } else if !current.is_empty() {
            *counts.entry(std::mem::take(&mut current)).or_insert(0) += 1;
        }
    }
    if !current.is_empty() {
        *counts.entry(current).or_insert(0) += 1;
    }

    let mut items: Vec<(Vec<u8>, usize)> = counts.into_iter().collect();
    items.sort_unstable_by(|a, b| b.1.cmp(&a.1).then_with(|| a.0.cmp(&b.0)));

    for (word, count) in items.into_iter().take(5) {
        let s = std::str::from_utf8(&word).unwrap();
        println!("{} {}", s, count);
    }
}
