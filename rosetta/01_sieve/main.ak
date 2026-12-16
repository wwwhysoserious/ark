if args.len < 2 err "usage: sieve <n>"
n = int(args[1])?
if n < 2
 print "count=0"
 ret 0
comp = new [n + 1]byte
p = 2
while p * p <= n
 if comp[p] == 0
  j = p * p
  while j <= n
   comp[j] = 1
   j += p
 p++
primes []int
for i in 2..n + 1
 if comp[i] == 0 primes.push(i)
print "count={primes.len}"
start = primes.len - 5 if primes.len > 5 else 0
tail = [str(primes[i]) for i in start..primes.len]
print "last5={tail.join(",")}"
