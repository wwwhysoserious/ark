fn atom(s: &mut &[u8]) -> i64 {
    if s[0] == b'(' {
        *s = &s[1..];
        let v = expr(s, 1);
        *s = &s[1..];
        return v;
    }
    let mut v = 0;
    while let Some(c @ b'0'..=b'9') = s.first() {
        v = v * 10 + (c - b'0') as i64;
        *s = &s[1..];
    }
    v
}

fn expr(s: &mut &[u8], min: i32) -> i64 {
    let mut v = atom(s);
    while let Some(&c) = s.first() {
        let p = match c {
            b'+' | b'-' => 1,
            b'*' | b'/' => 2,
            _ => 0,
        };
        if p < min {
            break;
        }
        *s = &s[1..];
        let r = expr(s, p + 1);
        v = match c {
            b'+' => v + r,
            b'-' => v - r,
            b'*' => v * r,
            _ => v / r,
        };
    }
    v
}

fn main() {
    for e in ["1+2*3", "(1+2)*3", "10/(5-3)*4", "2*(3+4)*5-6"] {
        println!("{e} = {}", expr(&mut e.as_bytes(), 1));
    }
}
