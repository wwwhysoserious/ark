use std::env;
use std::fs::File;
use std::io::{BufRead, BufReader};
use std::process;

fn main() {
    let path = match env::args_os().nth(1) {
        Some(p) => p,
        None => {
            eprintln!("Usage: stats <file>");
            process::exit(1);
        }
    };

    let file = match File::open(&path) {
        Ok(f) => f,
        Err(e) => {
            eprintln!("Error opening file: {}", e);
            process::exit(1);
        }
    };

    let reader = BufReader::new(file);
    let mut nums: Vec<f64> = Vec::new();

    for line_res in reader.lines() {
        let line = match line_res {
            Ok(l) => l,
            Err(e) => {
                eprintln!("Error reading file: {}", e);
                process::exit(1);
            }
        };

        let trimmed = line.trim();
        if trimmed.is_empty() {
            continue;
        }

        match trimmed.parse::<f64>() {
            Ok(val) if !val.is_nan() => nums.push(val),
            Ok(_) => {
                eprintln!("Invalid number: NaN");
                process::exit(1);
            }
            Err(e) => {
                eprintln!("Invalid number '{}': {}", trimmed, e);
                process::exit(1);
            }
        }
    }

    if nums.is_empty() {
        eprintln!("No numbers found in file");
        process::exit(1);
    }

    nums.sort_by(|a, b| a.partial_cmp(b).unwrap());

    let n = nums.len();
    let min = nums[0];
    let max = nums[n - 1];
    let sum: f64 = nums.iter().sum();
    let mean = sum / (n as f64);
    let median = if n % 2 == 1 {
        nums[n / 2]
    } else {
        (nums[n / 2 - 1] + nums[n / 2]) / 2.0
    };

    println!(
        "n={} min={:.2} max={:.2} mean={:.2} median={:.2}",
        n, min, max, mean, median
    );
}
