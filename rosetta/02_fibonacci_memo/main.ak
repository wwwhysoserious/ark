memo map[int]long

fn fib(n int) long
 if n <= 1 ret long(n)
 if n in memo ret memo[n]
 v = fib(n - 1) + fib(n - 2)
 memo[n] = v
 v

if args.len < 2 err "usage: fib <file>"
for l in read(args[1])?.lines
 t = l.trim
 if not t continue
 n = int(t)?
 print "fib({n})={fib(n)}"
print "cached={memo.len}"
