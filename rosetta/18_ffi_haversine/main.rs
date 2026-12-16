use std::env;
use std::fs;

struct Coord {
    lat: f64,
    lon: f64,
}

const PI: f64 = 3.14159265358979323846;
const R_KM: f64 = 6371.0;

fn rad(deg: f64) -> f64 {
    deg * PI / 180.0
}

fn haversine(a: &Coord, b: &Coord) -> f64 {
    let dlat = rad(b.lat - a.lat);
    let dlon = rad(b.lon - a.lon);
    let la1 = rad(a.lat);
    let la2 = rad(b.lat);
    let s1 = (dlat / 2.0).sin();
    let s2 = (dlon / 2.0).sin();
    let h = s1 * s1 + la1.cos() * la2.cos() * s2 * s2;
    2.0 * R_KM * h.sqrt().atan2((1.0 - h).sqrt())
}

fn main() {
    let args: Vec<String> = env::args().collect();
    if args.len() < 2 {
        eprintln!("usage: haversine <file>");
        std::process::exit(1);
    }
    let text = fs::read_to_string(&args[1]).expect("read failed");
    let mut tot = 0.0f64;
    for raw in text.lines() {
        let p: Vec<&str> = raw.split_whitespace().collect();
        if p.len() < 6 {
            continue;
        }
        let a = Coord { lat: p[1].parse().unwrap(), lon: p[2].parse().unwrap() };
        let b = Coord { lat: p[4].parse().unwrap(), lon: p[5].parse().unwrap() };
        let d = haversine(&a, &b);
        tot += d;
        println!("{}->{}: {:.2} km", p[0], p[3], d);
    }
    println!("total: {:.2} km", tot);
}
