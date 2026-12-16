fn fib(n: usize, memo: &mut [i64]) -> i64 {
    if n < 2 {
        return n as i64;
    }
    if memo[n] == 0 {
        memo[n] = fib(n - 1, memo) + fib(n - 2, memo);
    }
    memo[n]
}

fn main() {
    let mut memo = [0; 91];
    for n in [10, 50, 90] {
        println!("fib({n})={}", fib(n, &mut memo));
    }
}
