type Edge
 to int
 w long

if args.len < 2 err "usage: dijkstra <file>"
ls = read(args[1])?.lines
if ls.len < 1 err "empty"
hdr = ls[0].trim.split("")
n = int(hdr[0])?
src = int(hdr[1])?
adj = new [n][]Edge
for i in 1..ls.len
 t = ls[i].trim
 if not t continue
 p = t.split("")
 if p.len < 3 continue
 u = int(p[0])?
 v = int(p[1])?
 w = long(p[2])?
 adj[u].push(Edge{to: v, w: w})

inf = long(1000000000000)
dist = new [n]long
prev = new [n]int
vis = new [n]byte
for i in n
 dist[i] = inf
 prev[i] = -1
dist[src] = 0

for _ in n
 u = -1
 best = inf
 for i in n
  if vis[i] == 0 and dist[i] < best
   best = dist[i]
   u = i
 if u == -1 break
 vis[u] = 1
 for e in adj[u]
  nd = dist[u] + e.w
  if nd < dist[e.to]
   dist[e.to] = nd
   prev[e.to] = u

for v in n
 if dist[v] >= inf
  print "{v}: INF"
  continue
 rev []int
 cur = v
 while cur != -1
  rev.push(cur)
  cur = prev[cur]
 path []str
 i = rev.len - 1
 while i >= 0
  path.push(str(rev[i]))
  i--
 print "{v}: dist={dist[v]} path={path.join("->")}"
