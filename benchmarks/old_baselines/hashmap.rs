#[derive(Clone, Copy, Default)]
struct Slot<'a> {
    key: &'a str,
    val: i32,
}

struct Map<'a> {
    s: Vec<Slot<'a>>,
    len: usize,
}

fn hash(k: &str) -> u64 {
    k.bytes().fold(14695981039346656037, |h, c| (h ^ c as u64).wrapping_mul(1099511628211))
}

impl<'a> Map<'a> {
    fn find(&mut self, k: &str) -> &mut Slot<'a> {
        let mask = self.s.len() - 1;
        let mut i = hash(k) as usize & mask;
        while !self.s[i].key.is_empty() && self.s[i].key != k {
            i = (i + 1) & mask;
        }
        &mut self.s[i]
    }

    fn grow(&mut self) {
        let old = std::mem::replace(&mut self.s, vec![Slot::default(); self.s.len() * 2]);
        for o in old.into_iter().filter(|o| !o.key.is_empty()) {
            *self.find(o.key) = o;
        }
    }

    fn add(&mut self, k: &'a str, d: i32) {
        if self.len * 2 >= self.s.len() {
            self.grow();
        }
        let s = self.find(k);
        if s.key.is_empty() {
            s.key = k;
            self.len += 1;
        }
        self.find(k).val += d;
    }
}

fn main() {
    let words = ["the", "cat", "sat", "on", "the", "mat", "the", "end"];
    let mut m = Map { s: vec![Slot::default(); 8], len: 0 };
    for w in words {
        m.add(w, 1);
    }
    println!("distinct={} the={}", m.len, m.find("the").val);
}
