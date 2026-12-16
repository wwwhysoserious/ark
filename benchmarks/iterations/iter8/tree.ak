type Node
	key int
	l *Node
	r *Node

fn insert n, k
	if not n ret Node{key: k}
	if k < n.key n.l = insert(n.l, k)
	else if k > n.key n.r = insert(n.r, k)
	n

fn height n
	if not n ret 0
	a, b = height(n.l), height(n.r)
	1 + (a if a > b else b)

fn walk n
	if not n ret
	walk(n.l)
	print n.key
	walk(n.r)

scope
	root *Node
	for k in [50, 30, 70, 20, 40, 60, 80, 30]
		root = insert(root, k)
	walk(root)
	print "height={height(root)}"
