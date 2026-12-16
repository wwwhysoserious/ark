fn main() -> std::io::Result<()> {
    let a: Vec<String> = std::env::args().collect();
    if a.len() < 3 {
        eprintln!("usage: in out");
        std::process::exit(2);
    }
    let text = std::fs::read_to_string(&a[1])?;
    let out: String = text.lines().enumerate().map(|(i, line)| format!("{}: {line}\n", i + 1)).collect();
    std::fs::write(&a[2], out)?;
    println!("{} lines, {} bytes", text.lines().count(), text.len());
    Ok(())
}
