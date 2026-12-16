use std::env;
use std::fs;

struct Edge {
    to: usize,
    w: i64,
}

fn main() {
    let args: Vec<String> = env::args().collect();
    if args.len() < 2 {
        eprintln!("usage: dijkstra <file>");
        std::process::exit(1);
    }
    let text = fs::read_to_string(&args[1]).expect("read failed");
    let mut lines = text.lines();
    let hdr: Vec<usize> = lines
        .next()
        .unwrap()
        .split_whitespace()
        .map(|s| s.parse().unwrap())
        .collect();
    let (n, src) = (hdr[0], hdr[1]);
    let mut adj: Vec<Vec<Edge>> = (0..n).map(|_| Vec::new()).collect();
    for raw in lines {
        let p: Vec<&str> = raw.split_whitespace().collect();
        if p.len() < 3 {
            continue;
        }
        let u: usize = p[0].parse().unwrap();
        let v: usize = p[1].parse().unwrap();
        let w: i64 = p[2].parse().unwrap();
        adj[u].push(Edge { to: v, w });
    }

    const INF: i64 = 1_000_000_000_000;
    let mut dist = vec![INF; n];
    let mut prev = vec![None::<usize>; n];
    let mut vis = vec![false; n];
    dist[src] = 0;

    for _ in 0..n {
        let mut u = None;
        let mut best = INF;
        for i in 0..n {
            if !vis[i] && dist[i] < best {
                best = dist[i];
                u = Some(i);
            }
        }
        let Some(u) = u else { break };
        vis[u] = true;
        for e in &adj[u] {
            let nd = dist[u] + e.w;
            if nd < dist[e.to] {
                dist[e.to] = nd;
                prev[e.to] = Some(u);
            }
        }
    }

    for v in 0..n {
        if dist[v] >= INF {
            println!("{}: INF", v);
            continue;
        }
        let mut rev = Vec::new();
        let mut cur = Some(v);
        while let Some(c) = cur {
            rev.push(c.to_string());
            cur = prev[c];
        }
        rev.reverse();
        println!("{}: dist={} path={}", v, dist[v], rev.join("->"));
    }
}
