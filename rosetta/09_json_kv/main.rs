use std::collections::HashMap;
use std::env;
use std::fs;

enum Val {
    Str(String),
    Num(i64),
    Bool(bool),
}

struct Parser<'a> {
    s: &'a [u8],
    i: usize,
}

impl<'a> Parser<'a> {
    fn skip(&mut self) {
        while self.i < self.s.len() && self.s[self.i].is_ascii_whitespace() {
            self.i += 1;
        }
    }
    fn eat(&mut self, c: u8) -> Result<(), &'static str> {
        self.skip();
        if self.i < self.s.len() && self.s[self.i] == c {
            self.i += 1;
            Ok(())
        } else {
            Err("unexpected")
        }
    }
    fn parse_str(&mut self) -> Result<String, &'static str> {
        self.eat(b'"')?;
        let mut out = Vec::new();
        while self.i < self.s.len() && self.s[self.i] != b'"' {
            if self.s[self.i] == b'\\' {
                self.i += 1;
                if self.i >= self.s.len() {
                    return Err("bad escape");
                }
            }
            out.push(self.s[self.i]);
            self.i += 1;
        }
        self.eat(b'"')?;
        Ok(String::from_utf8(out).unwrap())
    }
    fn parse_val(&mut self) -> Result<Val, &'static str> {
        self.skip();
        if self.i >= self.s.len() {
            return Err("eof");
        }
        let c = self.s[self.i];
        if c == b'"' {
            return Ok(Val::Str(self.parse_str()?));
        }
        if c == b'-' || c.is_ascii_digit() {
            let neg = c == b'-';
            if neg {
                self.i += 1;
            }
            if self.i >= self.s.len() || !self.s[self.i].is_ascii_digit() {
                return Err("bad num");
            }
            let mut v: i64 = 0;
            while self.i < self.s.len() && self.s[self.i].is_ascii_digit() {
                v = v * 10 + (self.s[self.i] - b'0') as i64;
                self.i += 1;
            }
            return Ok(Val::Num(if neg { -v } else { v }));
        }
        if self.s[self.i..].starts_with(b"true") {
            self.i += 4;
            return Ok(Val::Bool(true));
        }
        if self.s[self.i..].starts_with(b"false") {
            self.i += 5;
            return Ok(Val::Bool(false));
        }
        Err("bad val")
    }
}

fn main() {
    let args: Vec<String> = env::args().collect();
    if args.len() < 3 {
        eprintln!("usage: json_kv <file> <key>...");
        std::process::exit(1);
    }
    let src = fs::read_to_string(&args[1]).expect("read failed");
    let mut p = Parser { s: src.as_bytes(), i: 0 };
    let mut obj = HashMap::new();
    p.eat(b'{').expect("expected {");
    p.skip();
    if p.i < p.s.len() && p.s[p.i] != b'}' {
        loop {
            let k = p.parse_str().expect("bad key");
            p.eat(b':').expect("expected :");
            let v = p.parse_val().expect("bad val");
            obj.insert(k, v);
            p.skip();
            if p.i >= p.s.len() || p.s[p.i] != b',' {
                break;
            }
            p.i += 1;
        }
    }
    p.eat(b'}').expect("expected }");
    for q in &args[2..] {
        match obj.get(q) {
            Some(Val::Str(v)) => println!("{}: str={}", q, v),
            Some(Val::Num(n)) => println!("{}: num={}", q, n),
            Some(Val::Bool(b)) => println!("{}: bool={}", q, b),
            None => println!("{}: <missing>", q),
        }
    }
}
