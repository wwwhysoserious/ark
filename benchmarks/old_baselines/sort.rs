fn quicksort(a: &mut [i32]) {
    if a.len() < 2 {
        return;
    }
    let last = a.len() - 1;
    a.swap(a.len() / 2, last);
    let p = a[last];
    let mut s = 0;
    for i in 0..last {
        if a[i] < p {
            a.swap(i, s);
            s += 1;
        }
    }
    a.swap(s, last);
    let (l, r) = a.split_at_mut(s);
    quicksort(l);
    quicksort(&mut r[1..]);
}

fn main() {
    let mut a = vec![0i32; 100000];
    let mut x: u32 = 12345;
    for v in a.iter_mut() {
        x = x.wrapping_mul(1103515245).wrapping_add(12345);
        *v = (x >> 8) as i32;
    }
    quicksort(&mut a);
    if a.windows(2).any(|w| w[0] > w[1]) {
        println!("not sorted");
        std::process::exit(1);
    }
    println!("sorted {} {}", a[0], a[a.len() - 1]);
}
