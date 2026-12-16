use std::env;
use std::fs;

fn main() {
    let args: Vec<String> = env::args().collect();
    if args.len() < 3 {
        eprintln!("usage: grep <file> <pattern>");
        std::process::exit(1);
    }
    let text = fs::read_to_string(&args[1]).expect("read failed");
    let pat = args[2].to_ascii_lowercase();
    let mut matches = 0usize;
    for (i, line) in text.lines().enumerate() {
        if line.to_ascii_lowercase().contains(&pat) {
            println!("{}:{}", i + 1, line);
            matches += 1;
        }
    }
    println!("matches={}", matches);
}
