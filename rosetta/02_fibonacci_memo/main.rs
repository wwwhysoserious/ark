use std::collections::HashMap;
use std::env;
use std::fs;

fn fib(n: i32, memo: &mut HashMap<i32, i64>) -> i64 {
    if n <= 1 {
        return n as i64;
    }
    if let Some(&v) = memo.get(&n) {
        return v;
    }
    let v = fib(n - 1, memo) + fib(n - 2, memo);
    memo.insert(n, v);
    v
}

fn main() {
    let args: Vec<String> = env::args().collect();
    if args.len() < 2 {
        eprintln!("usage: fib <file>");
        std::process::exit(1);
    }
    let text = fs::read_to_string(&args[1]).expect("read failed");
    let mut memo = HashMap::new();
    for line in text.lines() {
        let t = line.trim();
        if t.is_empty() {
            continue;
        }
        let n: i32 = t.parse().expect("bad int");
        println!("fib({})={}", n, fib(n, &mut memo));
    }
    println!("cached={}", memo.len());
}
