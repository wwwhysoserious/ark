enum Tok<'a> {
    Id(&'a str),
    Num(i64),
    Op(&'a str),
}

fn lex(s: &str) -> Vec<Tok<'_>> {
    let (b, mut i, mut out) = (s.as_bytes(), 0, vec![]);
    while i < b.len() {
        let j = i;
        i += 1;
        if b[j].is_ascii_whitespace() {
        } else if b[j].is_ascii_alphabetic() {
            while i < b.len() && b[i].is_ascii_alphanumeric() {
                i += 1;
            }
            out.push(Tok::Id(&s[j..i]));
        } else if b[j].is_ascii_digit() {
            while i < b.len() && b[i].is_ascii_digit() {
                i += 1;
            }
            out.push(Tok::Num(s[j..i].parse().unwrap()));
        } else {
            out.push(Tok::Op(&s[j..i]));
        }
    }
    out
}

fn main() {
    for t in lex("let x1 = 42 + y*(7-3)") {
        match t {
            Tok::Id(x) => println!("id {x}"),
            Tok::Num(v) => println!("num {v}"),
            Tok::Op(c) => println!("op {c}"),
        }
    }
}
