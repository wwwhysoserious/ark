use std::env;
use std::fs;

struct Vec2 {
    x: f64,
    y: f64,
}

fn add(a: &Vec2, b: &Vec2) -> Vec2 {
    Vec2 { x: a.x + b.x, y: a.y + b.y }
}

fn dot(a: &Vec2, b: &Vec2) -> f64 {
    a.x * b.x + a.y * b.y
}

fn norm2(v: &Vec2) -> f64 {
    v.x * v.x + v.y * v.y
}

fn mean(xs: &[f64]) -> f64 {
    if xs.is_empty() { 0.0 } else { xs.iter().sum::<f64>() / xs.len() as f64 }
}

fn main() {
    let args: Vec<String> = env::args().collect();
    if args.len() < 2 {
        eprintln!("usage: mod_math <file>");
        std::process::exit(1);
    }
    let text = fs::read_to_string(&args[1]).expect("read failed");
    let mut ns = Vec::new();
    for raw in text.lines() {
        let p: Vec<f64> = raw.split_whitespace().map(|s| s.parse().unwrap()).collect();
        if p.len() < 4 {
            continue;
        }
        let a = Vec2 { x: p[0], y: p[1] };
        let b = Vec2 { x: p[2], y: p[3] };
        let s = add(&a, &b);
        let d = dot(&a, &b);
        let cd = d.clamp(-10.0, 20.0);
        let n2 = norm2(&s);
        ns.push(n2);
        println!("sum=({:.2},{:.2}) dot={:.2} clamped={:.2} norm2={:.2}", s.x, s.y, d, cd, n2);
    }
    println!("mean_norm2={:.2}", mean(&ns));
}
