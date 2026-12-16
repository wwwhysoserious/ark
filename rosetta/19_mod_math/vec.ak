type Vec2
 x real
 y real

type UnusedVec3
 x real
 y real
 z real

fn _sq(v real) real = v * v

fn add(a Vec2, b Vec2) Vec2 = Vec2{x: a.x + b.x, y: a.y + b.y}

fn dot(a Vec2, b Vec2) real = a.x * b.x + a.y * b.y

fn norm2(v Vec2) real = _sq(v.x) + _sq(v.y)

fn cross_unused(a Vec2, b Vec2) real = a.x * b.y - a.y * b.x
