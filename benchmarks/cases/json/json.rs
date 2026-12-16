struct J<'a> {
    s: &'a [u8],
    n: i64,
    sum: i64,
}

impl J<'_> {
    fn peek(&mut self) -> u8 {
        self.s = self.s.trim_ascii_start();
        self.s.first().copied().unwrap_or(0)
    }

    fn eat(&mut self, c: u8) -> Option<()> {
        (self.peek() == c).then(|| self.s = &self.s[1..])
    }

    fn string(&mut self) -> Option<()> {
        self.eat(b'"')?;
        while self.s.first()? != &b'"' {
            self.s = &self.s[1..];
        }
        self.eat(b'"')
    }

    fn value(&mut self) -> Option<()> {
        let c = self.peek();
        self.n += 1;
        match c {
            b'[' | b'{' => {
                self.s = &self.s[1..];
                let stop = if c == b'[' { b']' } else { b'}' };
                if self.peek() != stop {
                    loop {
                        if c == b'{' {
                            self.string()?;
                            self.eat(b':')?;
                        }
                        self.value()?;
                        if self.peek() != b',' {
                            break;
                        }
                        self.s = &self.s[1..];
                    }
                }
                self.eat(stop)
            }
            b'"' => self.string(),
            b'-' | b'0'..=b'9' => {
                let neg = c == b'-';
                self.s = &self.s[neg as usize..];
                let mut v = 0;
                while let Some(d @ b'0'..=b'9') = self.s.first() {
                    v = v * 10 + (d - b'0') as i64;
                    self.s = &self.s[1..];
                }
                self.sum += if neg { -v } else { v };
                Some(())
            }
            b'a'..=b'z' => {
                while self.s.first()?.is_ascii_lowercase() {
                    self.s = &self.s[1..];
                }
                Some(())
            }
            _ => None,
        }
    }
}

fn main() {
    let docs = ["{\"a\": [1, 2, {\"b\": null}], \"c\": \"x\", \"d\": -4, \"e\": true}", "[1, 2,"];
    for d in docs {
        let mut j = J { s: d.as_bytes(), n: 0, sum: 0 };
        match j.value() {
            Some(()) => println!("values={} sum={}", j.n, j.sum),
            None => println!("invalid"),
        }
    }
}
