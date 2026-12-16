use std::env;
use std::fs;

struct Node {
    key: i32,
    l: Option<Box<Node>>,
    r: Option<Box<Node>>,
}

fn insert(n: Option<Box<Node>>, k: i32) -> Option<Box<Node>> {
    match n {
        None => Some(Box::new(Node { key: k, l: None, r: None })),
        Some(mut node) => {
            if k < node.key {
                node.l = insert(node.l, k);
            } else if k > node.key {
                node.r = insert(node.r, k);
            }
            Some(node)
        }
    }
}

fn find(mut cur: &Option<Box<Node>>, k: i32) -> bool {
    while let Some(node) = cur {
        if k == node.key {
            return true;
        }
        cur = if k < node.key { &node.l } else { &node.r };
    }
    false
}

fn height(n: &Option<Box<Node>>) -> usize {
    match n {
        None => 0,
        Some(node) => 1 + height(&node.l).max(height(&node.r)),
    }
}

fn count(n: &Option<Box<Node>>) -> usize {
    match n {
        None => 0,
        Some(node) => 1 + count(&node.l) + count(&node.r),
    }
}

fn inorder(n: &Option<Box<Node>>, out: &mut Vec<String>) {
    if let Some(node) = n {
        inorder(&node.l, out);
        out.push(node.key.to_string());
        inorder(&node.r, out);
    }
}

fn main() {
    let args: Vec<String> = env::args().collect();
    if args.len() < 2 {
        eprintln!("usage: bst <file>");
        std::process::exit(1);
    }
    let text = fs::read_to_string(&args[1]).expect("read failed");
    let mut root: Option<Box<Node>> = None;
    for raw in text.lines() {
        let p: Vec<&str> = raw.split_whitespace().collect();
        if p.is_empty() {
            continue;
        }
        match p[0] {
            "INS" => root = insert(root, p[1].parse().unwrap()),
            "FIND" => {
                let k: i32 = p[1].parse().unwrap();
                println!("find {}: {}", k, find(&root, k));
            }
            "HEIGHT" => println!("height={}", height(&root)),
            "COUNT" => println!("count={}", count(&root)),
            "INORDER" => {
                let mut out = Vec::new();
                inorder(&root, &mut out);
                println!("inorder={}", out.join(","));
            }
            _ => {}
        }
    }
}
