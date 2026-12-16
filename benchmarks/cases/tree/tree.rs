struct Node {
    key: i32,
    l: Option<Box<Node>>,
    r: Option<Box<Node>>,
}

fn insert(n: &mut Option<Box<Node>>, k: i32) {
    match n {
        None => *n = Some(Box::new(Node { key: k, l: None, r: None })),
        Some(b) if k < b.key => insert(&mut b.l, k),
        Some(b) if k > b.key => insert(&mut b.r, k),
        _ => {}
    }
}

fn height(n: &Option<Box<Node>>) -> i32 {
    n.as_ref().map_or(0, |b| 1 + height(&b.l).max(height(&b.r)))
}

fn walk(n: &Option<Box<Node>>) {
    if let Some(b) = n {
        walk(&b.l);
        println!("{}", b.key);
        walk(&b.r);
    }
}

fn main() {
    let mut root = None;
    for k in [50, 30, 70, 20, 40, 60, 80, 30] {
        insert(&mut root, k);
    }
    walk(&root);
    println!("height={}", height(&root));
}
