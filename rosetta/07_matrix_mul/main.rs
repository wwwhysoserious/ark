use std::env;
use std::fs;

fn main() {
    let args: Vec<String> = env::args().collect();
    if args.len() < 2 {
        eprintln!("usage: matmul <file>");
        std::process::exit(1);
    }
    let text = fs::read_to_string(&args[1]).expect("read failed");
    let mut it = text.split_whitespace();
    let n: usize = it.next().expect("missing n").parse().expect("bad n");
    let nn = n * n;
    let a: Vec<i64> = (0..nn).map(|_| it.next().unwrap().parse().unwrap()).collect();
    let b: Vec<i64> = (0..nn).map(|_| it.next().unwrap().parse().unwrap()).collect();
    let mut c = vec![0i64; nn];
    for i in 0..n {
        for k in 0..n {
            let aik = a[i * n + k];
            for j in 0..n {
                c[i * n + j] += aik * b[k * n + j];
            }
        }
    }
    let mut trace: i64 = 0;
    for i in 0..n {
        let row: Vec<String> = (0..n).map(|j| c[i * n + j].to_string()).collect();
        println!("{}", row.join(" "));
        trace += c[i * n + i];
    }
    println!("trace={}", trace);
}
