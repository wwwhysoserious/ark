if args.len < 2
 err "missing input file"
xs []real
for l in read(args[1])?.lines
 t = l.trim
 if t.len == 0
  continue
 val = real(t)?
 xs.push(val)
if xs.len == 0
 err "empty input"
sort(xs)
n = xs.len
min_v = xs[0]
max_v = xs[n - 1]
sum = 0.0
for x in xs
 sum += x
mean = sum / real(n)
med = 0.0
if n % 2 == 1
 med = xs[n / 2]
else
 med = (xs[n / 2 - 1] + xs[n / 2]) / 2.0
print "n={n} min={min_v:.2} max={max_v:.2} mean={mean:.2} median={med:.2}"
