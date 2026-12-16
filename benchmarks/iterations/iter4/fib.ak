fn fib n, memo
	if n < 2
		ret n
	memo[n] or= fib(n - 1, memo) + fib(n - 2, memo)
	memo[n]

fn main
	memo = new [91]long
	for n in [10, 50, 90]
		print("fib({n})={fib(n, memo)}")
