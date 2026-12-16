use std::collections::HashMap;
use std::env;
use std::fs;
use std::io::{self, BufWriter, Write};
use std::process;

fn trim_ws(s: &str) -> &str {
    s.trim_matches(|c: char| c == ' ' || c == '\t' || c == '\r' || c == '\n')
}

fn main() {
    let args: Vec<String> = env::args().collect();
    if args.len() < 3 {
        let prog = args.get(0).map(|s| s.as_str()).unwrap_or("prog");
        let _ = writeln!(io::stderr(), "Usage: {} <ini_file> <queries_file>", prog);
        process::exit(1);
    }

    let ini_content = match fs::read_to_string(&args[1]) {
        Ok(content) => content,
        Err(err) => {
            let _ = writeln!(io::stderr(), "Failed to read INI file '{}': {}", args[1], err);
            process::exit(1);
        }
    };

    let queries_content = match fs::read_to_string(&args[2]) {
        Ok(content) => content,
        Err(err) => {
            let _ = writeln!(io::stderr(), "Failed to read queries file '{}': {}", args[2], err);
            process::exit(1);
        }
    };

    let mut sections: HashMap<String, HashMap<String, String>> = HashMap::new();
    let mut current_section = String::new();

    for raw_line in ini_content.split('\n') {
        let line = trim_ws(raw_line);
        if line.is_empty() || line.starts_with('#') {
            continue;
        }
        if line.len() >= 2 && line.starts_with('[') && line.ends_with(']') {
            let name = trim_ws(&line[1..line.len() - 1]);
            current_section = name.to_string();
            continue;
        }
        if let Some(pos) = line.find('=') {
            let key = trim_ws(&line[..pos]);
            let value = trim_ws(&line[pos + 1..]);
            sections
                .entry(current_section.clone())
                .or_insert_with(HashMap::new)
                .insert(key.to_string(), value.to_string());
        }
    }

    let stdout = io::stdout();
    let mut out = BufWriter::new(stdout.lock());

    for raw_line in queries_content.split('\n') {
        let query = trim_ws(raw_line);
        if query.is_empty() {
            continue;
        }
        let value = match query.find('.') {
            Some(pos) => {
                let sec = &query[..pos];
                let key = &query[pos + 1..];
                sections
                    .get(sec)
                    .and_then(|m| m.get(key))
                    .map(|s| s.as_str())
                    .unwrap_or("MISSING")
            }
            None => "MISSING",
        };
        if let Err(err) = writeln!(out, "{}={}", query, value) {
            let _ = writeln!(io::stderr(), "Write error: {}", err);
            process::exit(1);
        }
    }

    if let Err(err) = out.flush() {
        let _ = writeln!(io::stderr(), "Flush error: {}", err);
        process::exit(1);
    }
}
