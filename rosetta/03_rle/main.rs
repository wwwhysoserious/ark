use std::env;
use std::fs;

fn encode(s: &str) -> String {
    let bs = s.as_bytes();
    let mut out = String::new();
    let mut i = 0;
    while i < bs.len() {
        let c = bs[i];
        let mut run = 1;
        while i + run < bs.len() && bs[i + run] == c {
            run += 1;
        }
        out.push_str(&run.to_string());
        out.push(c as char);
        i += run;
    }
    out
}

fn decode(s: &str) -> Result<String, &'static str> {
    let bs = s.as_bytes();
    let mut out = Vec::new();
    let mut i = 0;
    while i < bs.len() {
        let mut cnt: usize = 0;
        while i < bs.len() && bs[i].is_ascii_digit() {
            cnt = cnt * 10 + (bs[i] - b'0') as usize;
            i += 1;
        }
        if i >= bs.len() || cnt == 0 {
            return Err("bad rle");
        }
        let c = bs[i];
        i += 1;
        for _ in 0..cnt {
            out.push(c);
        }
    }
    Ok(String::from_utf8(out).unwrap())
}

fn main() {
    let args: Vec<String> = env::args().collect();
    if args.len() < 2 {
        eprintln!("usage: rle <file>");
        std::process::exit(1);
    }
    let text = fs::read_to_string(&args[1]).expect("read failed");
    let mut raw_tot = 0usize;
    let mut enc_tot = 0usize;
    for l in text.lines() {
        let enc = encode(l);
        let dec = decode(&enc).expect("decode failed");
        raw_tot += l.len();
        enc_tot += enc.len();
        println!("{} ok={}", enc, dec == l);
    }
    println!("raw={} enc={}", raw_tot, enc_tot);
}
