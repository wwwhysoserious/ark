use std::env;
use std::fs;

fn eval_rpn(line: &str) -> Result<i64, &'static str> {
    let mut st: Vec<i64> = Vec::new();
    for tok in line.split_whitespace() {
        match tok {
            "+" | "-" | "*" | "/" => {
                let b = st.pop().ok_or("underflow")?;
                let a = st.pop().ok_or("underflow")?;
                let r = match tok {
                    "+" => a + b,
                    "-" => a - b,
                    "*" => a * b,
                    "/" => {
                        if b == 0 {
                            return Err("div by zero");
                        }
                        a / b
                    }
                    _ => unreachable!(),
                };
                st.push(r);
            }
            "dup" => {
                let v = *st.last().ok_or("underflow")?;
                st.push(v);
            }
            "swap" => {
                let n = st.len();
                if n < 2 {
                    return Err("underflow");
                }
                st.swap(n - 1, n - 2);
            }
            _ => {
                let v: i64 = tok.parse().map_err(|_| "bad num")?;
                st.push(v);
            }
        }
    }
    if st.len() != 1 {
        return Err("bad stack");
    }
    Ok(st[0])
}

fn main() {
    let args: Vec<String> = env::args().collect();
    if args.len() < 2 {
        eprintln!("usage: rpn <file>");
        std::process::exit(1);
    }
    let text = fs::read_to_string(&args[1]).expect("read failed");
    for raw in text.lines() {
        let l = raw.trim();
        if l.is_empty() {
            continue;
        }
        match eval_rpn(l) {
            Ok(v) => println!("OK {}", v),
            Err(_) => println!("ERR"),
        }
    }
}
