memo = new [91]long

fn fib n
	if n < 2 ret n
	memo[n] or= fib(n - 1) + fib(n - 2)
	memo[n]

for n in [10, 50, 90]
	print("fib({n})={fib(n)}")
