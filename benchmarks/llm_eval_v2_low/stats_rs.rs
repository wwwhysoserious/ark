use std::env;
use std::fs;
use std::process;

fn main() {
    let path = match env::args().nth(1) {
        Some(p) => p,
        None => {
            eprintln!("Usage: stats <file>");
            process::exit(1);
        }
    };

    let content = match fs::read_to_string(&path) {
        Ok(c) => c,
        Err(e) => {
            eprintln!("Error reading {}: {}", path, e);
            process::exit(1);
        }
    };

    let mut nums: Vec<f64> = Vec::new();
    for line in content.lines() {
        let trimmed = line.trim();
        if trimmed.is_empty() {
            continue;
        }
        match trimmed.parse::<f64>() {
            Ok(v) => nums.push(v),
            Err(e) => {
                eprintln!("Invalid number '{}': {}", trimmed, e);
                process::exit(1);
            }
        }
    }

    if nums.is_empty() {
        eprintln!("No numbers found in {}", path);
        process::exit(1);
    }

    nums.sort_by(|a, b| a.partial_cmp(b).unwrap_or(std::cmp::Ordering::Equal));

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
