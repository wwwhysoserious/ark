use std::env;

fn main() {
    let args: Vec<String> = env::args().collect();
    if args.len() < 2 {
        eprintln!("usage: sieve <n>");
        std::process::exit(1);
    }
    let n: usize = args[1].parse().expect("invalid n");
    if n < 2 {
        println!("count=0");
        return;
    }
    let mut comp = vec![false; n + 1];
    let mut p = 2;
    while p * p <= n {
        if !comp[p] {
            let mut j = p * p;
            while j <= n {
                comp[j] = true;
                j += p;
            }
        }
        p += 1;
    }
    let primes: Vec<usize> = (2..=n).filter(|&i| !comp[i]).collect();
    println!("count={}", primes.len());
    let start = primes.len().saturating_sub(5);
    let tail: Vec<String> = primes[start..].iter().map(|x| x.to_string()).collect();
    println!("last5={}", tail.join(","));
}
