type Node
 key int
 l *Node
 r *Node

fn insert(n *Node, k int) *Node
 if not n
  x = new Node
  x.key = k
  ret x
 if k < n.key n.l = insert(n.l, k)
 elif k > n.key n.r = insert(n.r, k)
 n

fn find(n *Node, k int) bool
 cur = n
 while cur
  if k == cur.key ret true
  cur = cur.l if k < cur.key else cur.r
 false

fn height(n *Node) int
 if not n ret 0
 a, b = height(n.l), height(n.r)
 1 + (a if a > b else b)

fn count(n *Node) int
 if not n ret 0
 1 + count(n.l) + count(n.r)

fn inorder(n *Node) str
 if not n ret ""
 l = inorder(n.l)
 r = inorder(n.r)
 s = str(n.key)
 if l s = l + "," + s
 if r s = s + "," + r
 s

if args.len < 2 err "usage: bst <file>"
ls = read(args[1])?.lines
scope
 root *Node
 for raw in ls
  t = raw.trim
  if not t continue
  p = t.split("")
  op = p[0]
  if op == "INS" root = insert(root, int(p[1])?)
  elif op == "FIND"
   k = int(p[1])?
   print "find {k}: {find(root, k)}"
  elif op == "HEIGHT" print "height={height(root)}"
  elif op == "COUNT" print "count={count(root)}"
  elif op == "INORDER" print "inorder={inorder(root)}"
