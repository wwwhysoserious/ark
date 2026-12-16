extern "C" "m"
 fn sin(x real) real
 fn cos(x real) real
 fn sqrt(x real) real
 fn atan2(y real, x real) real

type Coord
 lat real
 lon real

PI = 3.14159265358979323846
R_KM = 6371.0

fn rad(deg real) real = deg * PI / 180.0

fn haversine(a Coord, b Coord) real
 dlat = rad(b.lat - a.lat)
 dlon = rad(b.lon - a.lon)
 la1 = rad(a.lat)
 la2 = rad(b.lat)
 s1 = sin(dlat / 2.0)
 s2 = sin(dlon / 2.0)
 h = s1 * s1 + cos(la1) * cos(la2) * s2 * s2
 2.0 * R_KM * atan2(sqrt(h), sqrt(1.0 - h))

if args.len < 2 err "usage: haversine <file>"
tot = 0.0
for raw in read(args[1])?.lines
 l = raw.trim
 if not l continue
 p = l.split("")
 if p.len < 6 err "bad row"
 a = Coord{lat: real(p[1])?, lon: real(p[2])?}
 b = Coord{lat: real(p[4])?, lon: real(p[5])?}
 d = haversine(a, b)
 tot += d
 print "{p[0]}->{p[3]}: {d:.2} km"
print "total: {tot:.2} km"
