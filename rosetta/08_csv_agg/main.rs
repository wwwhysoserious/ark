use std::collections::BTreeMap;
use std::env;
use std::fs;

fn main() {
    let args: Vec<String> = env::args().collect();
    if args.len() < 2 {
        eprintln!("usage: csv_agg <file>");
        std::process::exit(1);
    }
    let text = fs::read_to_string(&args[1]).expect("read failed");
    let mut aggs: BTreeMap<String, (usize, f64)> = BTreeMap::new();
    let mut tot_cnt = 0usize;
    let mut tot_sum = 0.0f64;
    for raw in text.lines().skip(1) {
        let l = raw.trim();
        if l.is_empty() {
            continue;
        }
        let cols: Vec<&str> = l.split(',').collect();
        if cols.len() < 3 {
            eprintln!("bad row");
            std::process::exit(1);
        }
        let cat = cols[1].trim().to_string();
        let amt: f64 = cols[2].trim().parse().expect("bad amount");
        let e = aggs.entry(cat).or_insert((0, 0.0));
        e.0 += 1;
        e.1 += amt;
        tot_cnt += 1;
        tot_sum += amt;
    }
    for (cat, (cnt, sum)) in &aggs {
        println!("{}: count={} sum={:.2} avg={:.2}", cat, cnt, sum, sum / *cnt as f64);
    }
    println!("TOTAL: count={} sum={:.2}", tot_cnt, tot_sum);
}
