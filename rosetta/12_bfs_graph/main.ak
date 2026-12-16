fn bfs(adj [][]int, n int, src int, dst int) str
 dist = new [n]int
 prev = new [n]int
 for i in n
  dist[i] = -1
  prev[i] = -1
 q []int
 dist[src] = 0
 q.push(src)
 h = 0
 while h < q.len
  u = q[h]
  h++
  if u == dst break
  for v in adj[u]
   if dist[v] == -1
    dist[v] = dist[u] + 1
    prev[v] = u
    q.push(v)
 if dist[dst] == -1 ret "{src}->{dst}: unreachable"
 rev []int
 cur = dst
 while cur != -1
  rev.push(cur)
  cur = prev[cur]
 path []str
 i = rev.len - 1
 while i >= 0
  path.push(str(rev[i]))
  i--
 "{src}->{dst}: dist={dist[dst]} path={path.join("->")}"

if args.len < 2 err "usage: bfs <file>"
ls = read(args[1])?.lines
if ls.len < 1 err "empty"
n = int(ls[0].trim)?
adj = new [n][]int
for i in 1..ls.len
 t = ls[i].trim
 if not t continue
 p = t.split("")
 if p[0] == "E" and p.len >= 3
  u = int(p[1])?
  v = int(p[2])?
  adj[u].push(v)
 elif p[0] == "Q" and p.len >= 3
  s = int(p[1])?
  d = int(p[2])?
  print bfs(adj, n, s, d)
