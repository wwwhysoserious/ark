#!/usr/bin/env python3
"""Iteration-8 A/B: (1) mechanical transforms applied to ALL real ark cases, (2) snippet pairs from ab/pairs2.txt,
(3) 1-token word list. Writes benchmarks/ab/levers2.txt (every result, including the ones that get worse).
Delta = tokens(alternative) - tokens(current): POSITIVE = alternative costs more (current is better)."""
import re, sys
from pathlib import Path
import tiktoken
ROOT = Path(__file__).resolve().parent.parent
ENCS = [tiktoken.get_encoding(n) for n in ("o200k_base", "cl100k_base")]
nt = lambda t: [len(e.encode(t, disallowed_special=())) for e in ENCS]
SEG = re.compile(r'("(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])\'|#[^\n]*)')

def code(f):  # apply f to code segments only (not strings/chars/comments)
    return lambda s: "".join(p if i % 2 else f(p) for i, p in enumerate(SEG.split(s)))
def nospace(ops): return code(lambda p: re.sub(rf"(?<![<>=!+*/.-]) ({ops}) (?![=>])", r"\1", p))
T = {
 "no space around + - * / %": nospace(r"[-+*/%]"),
 "no space around == != <= >= < >": nospace(r"==|!=|<=|>=|<|>"),
 "no space around = += -= *=": nospace(r"=|\+=|-=|\*="),
 "no space after comma": code(lambda p: p.replace(", ", ",")),
 "dense: all four above": lambda s: T["no space after comma"](T["no space around = += -= *="](T["no space around == != <= >= < >"](T["no space around + - * / %"](s)))),
 "and/or/not -> && || !": code(lambda p: re.sub(r"\bnot ", "!", p.replace(" and ", " && ").replace(" or ", " || "))),
 "match arm -> becomes =>": code(lambda p: p.replace(" -> ", " => ")),
 "ret -> return": code(lambda p: re.sub(r"\bret\b", "return", p)),
 "else if -> elif": code(lambda p: p.replace("else if", "elif")),
 "fn -> func": code(lambda p: re.sub(r"^fn\b", "func", p, flags=re.M)),
 "fn -> def": code(lambda p: re.sub(r"^fn\b", "def", p, flags=re.M)),
 "x++ -> x += 1": code(lambda p: re.sub(r"(\w+)\+\+\n", r"\1 += 1\n", p)),
 ".len -> .length": code(lambda p: p.replace(".len", ".length")),
 ".len -> .size": code(lambda p: p.replace(".len", ".size")),
 "comment # -> //": lambda s: re.sub(r"^#", "//", s, flags=re.M),
 "indent tab -> 1 space": lambda s: re.sub(r"^\t+", lambda m: " " * len(m.group()), s, flags=re.M),
 "indent tab -> 2 spaces": lambda s: re.sub(r"^\t+", lambda m: "  " * len(m.group()), s, flags=re.M),
 "indent tab -> 4 spaces": lambda s: re.sub(r"^\t+", lambda m: "    " * len(m.group()), s, flags=re.M),
 "remove blank lines": lambda s: re.sub(r"\n\n+", "\n", s),
 "blank lines -> 1 (already) / double all": lambda s: s.replace("\n\n", "\n\n\n"),
 "no final newline": lambda s: s.rstrip("\n"),
 "extra final newline": lambda s: s + "\n",
 "x[0] -> *x (head deref)": code(lambda p: re.sub(r"\b(\w+)\[0\]", r"*\1", p)),
 "match arrow -> becomes ':'": code(lambda p: p.replace(" -> ", ": ")),
 "fn params with parens fn f(a, b)": code(lambda p: re.sub(r"^fn (\w+) ([\w, ]+?)( =.*)?$", lambda m: f"fn {m.group(1)}({m.group(2)}){m.group(3) or ''}", p, flags=re.M)),
 "combo iter9: elif + ':' arms + *x + 1-space indent": lambda s: T["indent tab -> 1 space"](T["x[0] -> *x (head deref)"](T["match arrow -> becomes ':'"](T["else if -> elif"](s)))),
 "strings use ' instead of \"": lambda s: re.sub(r'"((?:\\.|[^"\\\'])*)"', r"'\1'", s),
 "CRLF line endings": lambda s: s.replace("\n", "\r\n"),
}
def cases(d="iterations/iter8"): return {p.stem: p.read_text() for p in sorted((ROOT / "benchmarks" / d).glob("*.ak"))}  # mechanical A/B runs on the iter8 sources = the state BEFORE the iter9 levers
def pairs():
    out, cur, side = [], None, None
    for l in (ROOT / "benchmarks/ab/pairs2.txt").read_text().splitlines():
        if l.startswith("## "): cur = {"name": l[3:], "on": [], "off": []}; out.append(cur)
        elif l.startswith("--- "): side = l[4:]
        elif cur and side: cur[side].append(l)
    for c in out:
        for s in ("on", "off"): c[s] = "\n".join(c[s]) + ("\n" if not c["name"].startswith("trailing") else "")
    return out
def words():
    o = ENCS[0]; seen = set(); out = []
    for t in range(o.n_vocab):
        try: w = o.decode_single_token_bytes(t).decode().strip()
        except Exception: continue
        if re.fullmatch(r"[a-z]{2,8}", w) and w not in seen and all(len(e.encode(w)) == 1 and len(e.encode(" " + w)) == 1 and len(e.encode("a\n\t" + w)) - len(e.encode("a\n")) == 1 and len(e.encode("a\n" + w)) - len(e.encode("a\n")) == 1 for e in ENCS):
            seen.add(w); out.append(w)
    return out
SENS = {"standard (headline)": [], "no space after comma": ["no space after comma"], "dense (no spaces around ops/commas/=)": ["dense: all four above"]}
def sensitivity(tmp):
    """Spacing is language-independent, so measure all three languages under the same policy (C/Rust variants are compiled to prove they still build)."""
    import subprocess
    rustc = str(Path("~/.cache/rust/bin/rustc").expanduser()); out = []
    cur = cases("iterations/iter12")
    for lab, steps in SENS.items():
        tot = {"ak": [0, 0], "c": [0, 0], "rs": [0, 0]}; ok = True
        for d in sorted((ROOT / "benchmarks/cases").iterdir()):
            for ext in tot:
                src = cur[d.name] if ext == "ak" else (d / f"{d.name}.{ext}").read_text()
                for st in steps: src = T[st](src)
                if ext != "ak" and steps:
                    f = tmp / f"{d.name}.{ext}"; f.write_text(src)
                    r = subprocess.run(["gcc", "-Wall", "-Wextra", "-fsyntax-only", str(f)] if ext == "c" else [rustc, "--edition", "2021", "--emit=metadata", "--crate-type=bin", "-o", "/dev/null", str(f)], capture_output=True, text=True)
                    ok &= r.returncode == 0 and not r.stderr
                for i, v in enumerate(nt(src)): tot[ext][i] += v
        out.append((lab, tot, ok))
    return out
def main():
    cs = cases(); base = [sum(nt(s)[i] for s in cs.values()) for i in range(2)]
    L = ["# levers2 (generated by benchmarks/ab2.py). Delta = alternative - current ark; + means the alternative costs MORE (current is better), - means the alternative is cheaper.",
         f"# baseline: the 10 ark cases of iterations/iter8 (before any iter9+ lever) = {base[0]} / {base[1]} tokens (o200k / cl100k); the formatting-sensitivity table uses the CURRENT ark sources", "", "## Mechanical transforms over all ark cases of iter8 (total tokens)", "",
         "| transform | o200k | cl100k | delta o200k | delta cl100k | verdict |", "|---|---|---|---|---|---|"]
    for k, f in T.items():
        if f is None: continue
        tot = [sum(nt(f(s))[i] for s in cs.values()) for i in range(2)]; d = [tot[i] - base[i] for i in range(2)]
        L.append(f"| {k} | {tot[0]} | {tot[1]} | {d[0]:+d} | {d[1]:+d} | {'ALT CHEAPER' if max(d) < 0 else 'SAME' if max(d) == min(d) == 0 else 'ALT WORSE' if min(d) >= 0 else 'mixed'} |")
    L += ["", "## Snippet pairs (current vs alternative)", "", "| pair | current | alternative | delta (alt - current) | verdict |", "|---|---|---|---|---|"]
    for p in pairs():
        a, b = nt(p["on"]), nt(p["off"]); d = [b[i] - a[i] for i in range(2)]
        L.append(f"| {p['name']} | {a[0]} / {a[1]} | {b[0]} / {b[1]} | {d[0]:+d} / {d[1]:+d} | {'ALT CHEAPER' if max(d) < 0 else 'SAME' if max(d) == min(d) == 0 else 'ALT WORSE' if min(d) >= 0 else 'mixed'} |")
    import tempfile
    fin = cases("iterations/iter12"); ft = [sum(nt(x)[i] for x in fin.values()) for i in range(2)]
    L += ["", f"## Adopted levers, end to end: iter8 {base[0]} / {base[1]} -> iter12 {ft[0]} / {ft[1]} tokens ({ft[0]-base[0]:+d} / {ft[1]-base[1]:+d}; {ft[0]/base[0]-1:+.1%})"]
    L += ["", "## Formatting sensitivity (same spacing policy applied to ark, C and Rust; C/Rust variants must still compile with 0 warnings)", "",
          "| policy | ark | C | Rust | A vs C (o200k / cl100k) | A vs Rust | variants compile |", "|---|---|---|---|---|---|---|"]
    for lab, t, ok in sensitivity(Path(tempfile.mkdtemp())):
        L.append(f"| {lab} | {t['ak'][0]} / {t['ak'][1]} | {t['c'][0]} / {t['c'][1]} | {t['rs'][0]} / {t['rs'][1]} | {1-t['ak'][0]/t['c'][0]:.1%} / {1-t['ak'][1]/t['c'][1]:.1%} | {1-t['ak'][0]/t['rs'][0]:.1%} / {1-t['ak'][1]/t['rs'][1]:.1%} | {'yes' if ok else 'NO'} |")
    w = words(); L += ["", f"## Words costing 1 token (alone, after space, line start, line start after tab; marginal over the newline) in BOTH tokenizers: {len(w)}; first 400 by o200k rank (frequency proxy)", "", " ".join(w[:400]), ""]
    (ROOT / "benchmarks/ab/levers2.txt").write_text("\n".join(L) + "\n"); (ROOT / "benchmarks/ab/words1.txt").write_text("\n".join(w) + "\n")
    print("\n".join(L[:70]))
if __name__ == "__main__": main()
