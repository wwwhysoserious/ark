use io

type Slot
	key str
	val int

type Map
	s []Slot
	len int
	a *arena

fn hash(k str) ulong
	h = 14695981039346656037
	for c in k
		h = (h ^ c) * 1099511628211
	ret h

fn find(m *Map, k str) *Slot
	mask = m.s.len - 1
	i = hash(k) & mask
	while m.s[i].key.len > 0 and m.s[i].key != k
		i = (i + 1) & mask
	ret &m.s[i]

fn grow(m *Map)
	old = m.s
	m.s = new [old.len * 2]Slot in m.a
	for o in old
		if o.key.len > 0
			*find(m, o.key) = o

fn add(m *Map, k str, d int)
	if m.len * 2 >= m.s.len
		grow(m)
	s = find(m, k)
	if s.key.len == 0
		s.key = k
		m.len++
	s.val += d

fn main()!
	words = ["the", "cat", "sat", "on", "the", "mat", "the", "end"]
	arena a
		m = Map{s: new [8]Slot in a, a: a}
		for w in words
			add(&m, w, 1)
		say("distinct={m.len} the={find(&m, "the").val}")
