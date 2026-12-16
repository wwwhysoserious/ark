type Slot
	key str
	val int

type Map
	s []Slot
	len int

fn hash k
	h = 14695981039346656037
	for c in k
		h = (h ^ c) * 1099511628211
	h

fn find m, k
	mask = m.s.len - 1
	i = hash(k) & mask
	while m.s[i].key and m.s[i].key != k
		i = (i + 1) & mask
	m.s[i]

fn grow m
	old = m.s
	m.s = new [old.len * 2]Slot
	for o in old
		if o.key
			find(m, o.key) = o

fn add m, k, d
	if m.len * 2 >= m.s.len
		grow(m)
	s = find(m, k)
	if not s.key
		s.key = k
		m.len++
	s.val += d

fn main
	m = Map{s: new [8]Slot}
	for w in ["the", "cat", "sat", "on", "the", "mat", "the", "end"]
		add(m, w, 1)
	print("distinct={m.len} the={find(m, "the").val}")
