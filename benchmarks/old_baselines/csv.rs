use std::{env, fs, process};

/// Splits one CSV line. Handles "quoted, fields" and "" escapes.
fn split_row(line: &str) -> Vec<String> {
    let mut fields = Vec::new();
    let mut cur = String::new();
    let mut quoted = false;
    let mut chars = line.chars().peekable();
    while let Some(c) = chars.next() {
        match c {
            '"' if quoted && chars.peek() == Some(&'"') => {
                cur.push('"');
                chars.next();
            }
            '"' => quoted = !quoted,
            ',' if !quoted => fields.push(std::mem::take(&mut cur)),
            _ => cur.push(c),
        }
    }
    fields.push(cur);
    fields
}

fn main() {
    let path = env::args().nth(1).unwrap_or_else(|| "data.csv".into());
    let text = match fs::read_to_string(&path) {
        Ok(t) => t,
        Err(e) => {
            eprintln!("{path}: {e}");
            process::exit(1);
        }
    };
    let (mut rows, mut sum) = (0, 0.0);
    for line in text.lines() {
        let f = split_row(line);
        if f.len() < 2 {
            continue;
        }
        rows += 1;
        sum += f[1].trim().parse::<f64>().unwrap_or(0.0);
    }
    println!("rows={rows} sum={sum:.2}");
}
