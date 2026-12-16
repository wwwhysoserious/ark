nums []real
for l in read(args[1])?.lines
 s = l.trim
 if s.len > 0
  nums.push(real(s)?)
nums.sort
n = nums.len
min = nums[0]
max = nums[n - 1]
sum = 0.0
for x in nums sum += x
mean = sum / n
median = nums[n / 2] if n % 2 == 1 else (nums[n / 2 - 1] + nums[n / 2]) / 2.0
print "n={n} min={min:.2} max={max:.2} mean={mean:.2} median={median:.2}"
