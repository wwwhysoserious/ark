use std::env;
use std::fs;

const ALPH: &[u8] = b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";

fn b64_enc(s: &[u8]) -> String {
    let mut out = Vec::with_capacity(s.len().div_ceil(3) * 4);
    let mut i = 0;
    while i < s.len() {
        let a = s[i] as u32;
        let b = if i + 1 < s.len() { s[i + 1] as u32 } else { 0 };
        let c = if i + 2 < s.len() { s[i + 2] as u32 } else { 0 };
        let v = (a << 16) | (b << 8) | c;
        out.push(ALPH[((v >> 18) & 63) as usize]);
        out.push(ALPH[((v >> 12) & 63) as usize]);
        out.push(if i + 1 < s.len() { ALPH[((v >> 6) & 63) as usize] } else { b'=' });
        out.push(if i + 2 < s.len() { ALPH[(v & 63) as usize] } else { b'=' });
        i += 3;
    }
    String::from_utf8(out).unwrap()
}

fn b64_val(c: u8) -> Option<u32> {
    match c {
        b'A'..=b'Z' => Some((c - b'A') as u32),
        b'a'..=b'z' => Some((c - b'a' + 26) as u32),
        b'0'..=b'9' => Some((c - b'0' + 52) as u32),
        b'+' => Some(62),
        b'/' => Some(63),
        _ => None,
    }
}

fn b64_dec(s: &str) -> Result<String, &'static str> {
    let bs = s.as_bytes();
    if bs.len() % 4 != 0 {
        return Err("bad len");
    }
    let mut out = Vec::with_capacity((bs.len() / 4) * 3);
    for ch in bs.chunks_exact(4) {
        let v0 = b64_val(ch[0]).ok_or("bad char")?;
        let v1 = b64_val(ch[1]).ok_or("bad char")?;
        let p2 = ch[2] == b'=';
        let p3 = ch[3] == b'=';
        let v2 = if p2 { 0 } else { b64_val(ch[2]).ok_or("bad char")? };
        let v3 = if p3 { 0 } else { b64_val(ch[3]).ok_or("bad char")? };
        let v = (v0 << 18) | (v1 << 12) | (v2 << 6) | v3;
        out.push(((v >> 16) & 255) as u8);
        if !p2 {
            out.push(((v >> 8) & 255) as u8);
        }
        if !p3 {
            out.push((v & 255) as u8);
        }
    }
    Ok(String::from_utf8(out).unwrap())
}

fn main() {
    let args: Vec<String> = env::args().collect();
    if args.len() < 2 {
        eprintln!("usage: base64 <file>");
        std::process::exit(1);
    }
    let text = fs::read_to_string(&args[1]).expect("read failed");
    let mut all_ok = true;
    let mut cnt = 0usize;
    for l in text.lines() {
        let enc = b64_enc(l.as_bytes());
        let dec = b64_dec(&enc).expect("decode failed");
        let ok = dec == l;
        if !ok {
            all_ok = false;
        }
        cnt += 1;
        println!("{} ok={}", enc, ok);
    }
    println!("lines={} all_ok={}", cnt, all_ok);
}
