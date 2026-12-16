fn clamp(x real, lo real, hi real) real
 if x < lo ret lo
 if x > hi ret hi
 x

fn mean(xs []real) real
 if xs.len == 0 ret 0.0
 s = 0.0
 for x in xs s += x
 s / real(xs.len)

fn harmonic_unused(xs []real) real
 if xs.len == 0 ret 0.0
 s = 0.0
 for x in xs s += 1.0 / x
 real(xs.len) / s
