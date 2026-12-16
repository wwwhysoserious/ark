use vec
use stats_mod

if args.len < 2 err "usage: mod_math <file>"
ns []real
for raw in read(args[1])?.lines
 l = raw.trim
 if not l continue
 p = l.split("")
 if p.len < 4 err "bad row"
 a = vec.Vec2{x: real(p[0])?, y: real(p[1])?}
 b = vec.Vec2{x: real(p[2])?, y: real(p[3])?}
 s = vec.add(a, b)
 d = vec.dot(a, b)
 cd = stats_mod.clamp(d, -10.0, 20.0)
 n2 = vec.norm2(s)
 ns.push(n2)
 print "sum=({s.x:.2},{s.y:.2}) dot={d:.2} clamped={cd:.2} norm2={n2:.2}"
print "mean_norm2={stats_mod.mean(ns):.2}"
