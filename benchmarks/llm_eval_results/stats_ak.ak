fn sift_down(a []real, start long, end long)
 root = start
 while root * 2 + 1 <= end
  child = root * 2 + 1
  if child + 1 <= end
   if a[child] < a[child + 1] child++
  if a[root] < a[child]
   swap a[root], a[child]
   root = child
  else
   break

fn sort_reals(a []real)
 n = a.len
 start = n / 2 - 1
 while start >= 0
  sift_down a, start, n - 1
  start--
 end = n - 1
 while end > 0
  swap a[0], a[end]
  end--
  sift_down a, 0, end

if args.len < 2 err "usage: stats <file>"
ls = read(args[1])?.lines
if ls.len == 0 err "empty input"
nums = new [ls.len]real
n long = 0
sum = 0.0
for line in ls
 s = line.trim
 if s
  v = real(s)?
  nums[n++] = v
  sum += v
if n == 0 err "no numbers"
sort_reals nums[..n]
min_v = nums[0]
max_v = nums[n - 1]
mean_v = sum / real(n)
med_v = 0.0
if n % 2 == 1
 med_v = nums[n / 2]
else
 med_v = (nums[n / 2 - 1] + nums[n / 2]) / 2.0
print "n={n} min={min_v:.2} max={max_v:.2} mean={mean_v:.2} median={med_v:.2}"
