fn quicksort a
	if a.len < 2 ret
	last = a.len - 1
	swap(a[a.len / 2], a[last])
	p, s = a[last], 0
	for i in 0..last
		if a[i] < p
			swap(a[i], a[s])
			s++
	swap(a[s], a[last])
	quicksort(a[..s])
	quicksort(a[s + 1..])

a, x = new [100000]int, 12345u
for v in a
	x = x * 1103515245 + 12345
	v = x >> 8
quicksort(a)
if not sorted(a) err "not sorted"
print("sorted {a[0]} {a[a.len - 1]}")
