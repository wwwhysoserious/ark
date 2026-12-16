/// Splits one CSV line. Handles "quoted, fields" and "" escapes.
fn split(s: &str) -> Vec<String> {
    let (mut f, mut cur, mut q, mut e) = (vec![], String::new(), false, false);
    for c in s.chars() {
        if c == '"' {
            if e {
                cur.push(c);
            }
            e = q;
            q = !q;
        } else if c == ',' && !q {
            f.push(std::mem::take(&mut cur));
            e = false;
        } else {
            cur.push(c);
            e = false;
        }
    }
    f.push(cur);
    f
}

fn main() -> std::io::Result<()> {
    let path = std::env::args().nth(1).unwrap_or("data.csv".into());
    let (mut rows, mut sum) = (0, 0.0);
    for line in std::fs::read_to_string(path)?.lines() {
        let f = split(line);
        if f.len() > 1 {
            rows += 1;
            sum += f[1].trim().parse().unwrap_or(0.0);
        }
    }
    println!("rows={rows} sum={sum:.2}");
    Ok(())
}
