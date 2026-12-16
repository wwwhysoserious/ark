use std::collections::VecDeque;
use std::env;
use std::fs;

fn bfs(adj: &[Vec<usize>], src: usize, dst: usize) {
    let n = adj.len();
    let mut dist = vec![-1i32; n];
    let mut prev = vec![None::<usize>; n];
    let mut q = VecDeque::new();
    dist[src] = 0;
    q.push_back(src);
    while let Some(u) = q.pop_front() {
        if u == dst {
            break;
        }
        for &v in &adj[u] {
            if dist[v] == -1 {
                dist[v] = dist[u] + 1;
                prev[v] = Some(u);
                q.push_back(v);
            }
        }
    }
    if dist[dst] == -1 {
        println!("{}->{}: unreachable", src, dst);
        return;
    }
    let mut rev = Vec::new();
    let mut cur = Some(dst);
    while let Some(x) = cur {
        rev.push(x.to_string());
        cur = prev[x];
    }
    rev.reverse();
    println!("{}->{}: dist={} path={}", src, dst, dist[dst], rev.join("->"));
}

fn main() {
    let args: Vec<String> = env::args().collect();
    if args.len() < 2 {
        eprintln!("usage: bfs <file>");
        std::process::exit(1);
    }
    let text = fs::read_to_string(&args[1]).expect("read failed");
    let mut lines = text.lines();
    let n: usize = lines.next().unwrap().trim().parse().unwrap();
    let mut adj = vec![Vec::new(); n];
    for raw in lines {
        let p: Vec<&str> = raw.split_whitespace().collect();
        if p.len() < 3 {
            continue;
        }
        let a: usize = p[1].parse().unwrap();
        let b: usize = p[2].parse().unwrap();
        match p[0] {
            "E" => adj[a].push(b),
            "Q" => bfs(&adj, a, b),
            _ => {}
        }
    }
}
