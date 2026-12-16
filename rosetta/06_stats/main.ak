extern "C" "m"
 fn sqrt(x real) real

if args.len < 2 err "usage: stats <file>"
xs []real
for tok in read(args[1])?.split("")
 xs.push(real(tok)?)
if xs.len == 0 err "empty input"
xs.sort()
sum = 0.0
for x in xs sum += x
n = xs.len
mean = sum / real(n)
med = xs[n / 2] if n % 2 == 1 else (xs[n / 2 - 1] + xs[n / 2]) / 2.0
vsum = 0.0
for x in xs
 d = x - mean
 vsum += d * d
sd = sqrt(vsum / real(n))
print "n={n}"
print "min={xs[0]:.2}"
print "max={xs[n - 1]:.2}"
print "mean={mean:.2}"
print "median={med:.2}"
print "stddev={sd:.2}"
