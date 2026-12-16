use io

fn quicksort(a []int)
	if a.len < 2
		ret
	last = a.len - 1
	swap(a[a.len / 2], a[last])
	p = a[last]
	s = 0
	for i in 0..last
		if a[i] < p
			swap(a[i], a[s])
			s++
	swap(a[s], a[last])
	quicksort(a[..s])
	quicksort(a[s + 1..])

fn main()!
	arena m
		a = new [100000]int in m
		x = uint(12345)
		for i in 0..a.len
			x = x * 1103515245 + 12345
			a[i] = int(x >> 8)
		quicksort(a)
		for i in 1..a.len
			if a[i - 1] > a[i]
				say("not sorted")
				err 1
		say("sorted {a[0]} {a[a.len - 1]}")
