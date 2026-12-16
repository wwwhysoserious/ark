use std::env;
use std::fs;

fn main() {
    let args: Vec<String> = env::args().collect();
    if args.len() < 2 {
        eprintln!("usage: stats <file>");
        std::process::exit(1);
    }
    let text = fs::read_to_string(&args[1]).expect("read failed");
    let mut xs: Vec<f64> = text
        .split_whitespace()
        .map(|s| s.parse::<f64>().expect("bad float"))
        .collect();
    if xs.is_empty() {
        eprintln!("empty input");
        std::process::exit(1);
    }
    xs.sort_by(|a, b| a.total_cmp(b));
    let n = xs.len();
    let mean = xs.iter().sum::<f64>() / n as f64;
    let med = if n % 2 == 1 {
        xs[n / 2]
    } else {
        (xs[n / 2 - 1] + xs[n / 2]) / 2.0
    };
    let var = xs.iter().map(|&x| (x - mean).powi(2)).sum::<f64>() / n as f64;
    let sd = var.sqrt();
    println!("n={}", n);
    println!("min={:.2}", xs[0]);
    println!("max={:.2}", xs[n - 1]);
    println!("mean={:.2}", mean);
    println!("median={:.2}", med);
    println!("stddev={:.2}", sd);
}
