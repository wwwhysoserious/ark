use std::collections::BTreeSet;
use std::env;
use std::fs;

fn read_set(path: &str) -> BTreeSet<String> {
    fs::read_to_string(path)
        .expect("read failed")
        .lines()
        .filter(|l| !l.is_empty())
        .map(|l| l.to_string())
        .collect()
}

fn main() {
    let args: Vec<String> = env::args().collect();
    if args.len() < 3 {
        eprintln!("usage: diff_lines <a> <b>");
        std::process::exit(1);
    }
    let a = read_set(&args[1]);
    let b = read_set(&args[2]);
    let only_a: Vec<&str> = a.difference(&b).map(|s| s.as_str()).collect();
    let only_b: Vec<&str> = b.difference(&a).map(|s| s.as_str()).collect();
    let common: Vec<&str> = a.intersection(&b).map(|s| s.as_str()).collect();
    for s in &only_a {
        println!("- {}", s);
    }
    for s in &only_b {
        println!("+ {}", s);
    }
    for s in &common {
        println!("= {}", s);
    }
    println!("only_a={} only_b={} common={}", only_a.len(), only_b.len(), common.len());
    println!("shared: {}", common.join(", "));
}
