"""Comprehensive tests for ark v0.2: multi-file `use` modules, formal tree-shaking,
native `map[K]V`, dynamic `push`, and `core/` builtins (`lower`, `split`, `join`, `sort`, `str`, `trim`).
"""
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
ARK = str(ROOT / "compiler" / "ark")
LINE_RE = re.compile(r"^[A-Z][0-9A-Z]*@\d+:\d+ .+$")


def write_files(td: Path, files: dict[str, str]):
    for rel, content in files.items():
        p = td / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")


def build_and_run_files(files: dict[str, str], entry="main.ak", args=None, include_dirs=None, small=False):
    with tempfile.TemporaryDirectory(prefix="arkv2_") as td_s:
        td = Path(td_s)
        write_files(td, files)
        out = td / "prog"
        cmd = [ARK, "build", "--werror", str(td / entry), "-o", str(out)]
        if small:
            cmd.append("--small")
        for inc in include_dirs or []:
            cmd.extend(["-I", str(td / inc)])
        b = subprocess.run(cmd, capture_output=True, text=True)
        if b.returncode != 0:
            raise AssertionError(f"build failed (rc={b.returncode}):\nstderr: {b.stderr}\nstdout: {b.stdout}")
        sz = out.stat().st_size
        r = subprocess.run([str(out), *(args or [])], capture_output=True, text=True, cwd=td)
        return r, sz


def emit_c_files(files: dict[str, str], entry="main.ak", include_dirs=None):
    with tempfile.TemporaryDirectory(prefix="arkv2_") as td_s:
        td = Path(td_s)
        write_files(td, files)
        cmd = [ARK, "emit-c", str(td / entry)]
        for inc in include_dirs or []:
            cmd.extend(["-I", str(td / inc)])
        return subprocess.run(cmd, capture_output=True, text=True)


def check_files(files: dict[str, str], entry="main.ak", include_dirs=None):
    with tempfile.TemporaryDirectory(prefix="arkv2_") as td_s:
        td = Path(td_s)
        write_files(td, files)
        cmd = [ARK, "check", str(td / entry)]
        for inc in include_dirs or []:
            cmd.extend(["-I", str(td / inc)])
        return subprocess.run(cmd, capture_output=True, text=True)


class TestModulesAndTreeShaking(unittest.TestCase):
    def test_relative_and_subdir_modules(self):
        files = {
            "math.ak": (
                "fn _secret x = x * 10\n"
                "fn add(a int, b int) int = a + b\n"
                "fn scaled x = _secret(x) + 1\n"
            ),
            "util/geom.ak": (
                "type Pt\n"
                " x int\n"
                " y int = 5\n"
                "fn sum_pt(p Pt) int = p.x + p.y\n"
            ),
            "main.ak": (
                "use io\n"
                "use fs\n"
                "use str\n"
                "use net\n"
                "use mem\n"
                "use sys\n"
                "use math\n"
                "use util/geom\n"
                "p geom.Pt = geom.Pt{x: 3}\n"
                "q Pt = Pt{x: 4, y: 6}\n"
                'print "{math.add(2, 3)} {scaled(4)} {geom.sum_pt(p)} {sum_pt(q)}"\n'
            ),
        }
        r, _ = build_and_run_files(files)
        self.assertEqual(r.returncode, 0)
        self.assertEqual(r.stdout, "5 41 8 10\n")

    def test_include_dir_flag(self):
        files = {
            "libs/ops/calc.ak": "fn mul a, b = a * b\n",
            "app/main.ak": (
                "use ops/calc\n"
                "print calc.mul(6, 7)\n"
            ),
        }
        r, _ = build_and_run_files(files, entry="app/main.ak", include_dirs=["libs"])
        self.assertEqual(r.returncode, 0)
        self.assertEqual(r.stdout, "42\n")

    def test_symbol_collision_isolation_and_mangling(self):
        files = {
            "a.ak": (
                "type Box\n"
                " v int\n"
                "fn _helper x = x + 1\n"
                "fn calc(b Box) int = _helper(b.v)\n"
            ),
            "b.ak": (
                "type Box\n"
                " v int\n"
                "fn _helper x = x * 10\n"
                "fn calc(b Box) int = _helper(b.v)\n"
            ),
            "main.ak": (
                "use a\n"
                "use b\n"
                "ba a.Box = a.Box{v: 3}\n"
                "bb b.Box = b.Box{v: 3}\n"
                'print "{a.calc(ba)} {b.calc(bb)}"\n'
            ),
        }
        r, _ = build_and_run_files(files)
        self.assertEqual(r.returncode, 0)
        self.assertEqual(r.stdout, "4 30\n")
        # Ambiguous unqualified call must report U3
        amb = dict(files)
        amb["main.ak"] = "use a\nuse b\nprint calc(a.Box{v: 1})\n"
        c = check_files(amb)
        self.assertNotEqual(c.returncode, 0)
        line = c.stderr.strip().splitlines()[0]
        self.assertRegex(line, LINE_RE)
        self.assertTrue(line.startswith("U3@"))

    def test_private_symbol_rejected(self):
        files = {
            "m.ak": "fn _priv x = x\nfn pub x = _priv(x)\n",
            "main.ak": "use m\nprint m._priv(1)\n",
        }
        c = check_files(files)
        self.assertNotEqual(c.returncode, 0)
        line = c.stderr.strip().splitlines()[0]
        self.assertRegex(line, LINE_RE)
        self.assertTrue(line.startswith("U3@"))

    def test_import_cycle_detected_one_line(self):
        files = {
            "a.ak": "use b\nfn fa x = b.fb(x)\n",
            "b.ak": "use a\nfn fb x = a.fa(x)\n",
            "main.ak": "use a\nprint a.fa(1)\n",
        }
        c = check_files(files)
        self.assertNotEqual(c.returncode, 0)
        lines = [l for l in c.stderr.splitlines() if l.strip()]
        self.assertEqual(len(lines), 1)
        self.assertRegex(lines[0], LINE_RE)
        self.assertTrue(lines[0].startswith("U2@"))

    def test_missing_module_detected_one_line(self):
        files = {"main.ak": "use nonexistent/mod\nprint 1\n"}
        c = check_files(files)
        self.assertNotEqual(c.returncode, 0)
        lines = [l for l in c.stderr.splitlines() if l.strip()]
        self.assertEqual(len(lines), 1)
        self.assertRegex(lines[0], LINE_RE)
        self.assertTrue(lines[0].startswith("U1@"))

    def test_qualified_sum_type_and_match(self):
        files = {
            "tok.ak": (
                "type Tok = Num int | End\n"
                "fn make_num(n int) Tok = Num(n)\n"
            ),
            "main.ak": (
                "use tok\n"
                "t = tok.make_num(99)\n"
                "match t\n"
                " tok.Num v: print v\n"
                " tok.End: print 0\n"
            ),
        }
        r, _ = build_and_run_files(files)
        self.assertEqual(r.returncode, 0)
        self.assertEqual(r.stdout, "99\n")

    def test_formal_tree_shaking_imported_module(self):
        files = {
            "mylib.ak": (
                'extern "C" "m"\n'
                " fn cos(x real) real\n"
                "type DeadStruct\n"
                " z int\n"
                "fn f1(x int) int = x + 1\n"
                "fn f2(x int) int = x + 2\n"
                "fn f3(x int) int = f4(x) + 3\n"
                "fn f4(x int) int\n"
                " d = DeadStruct{z: x}\n"
                " ret f5(d.z)\n"
                "fn f5(x int) int = int(cos(real(x)))\n"
            ),
            "main.ak": (
                "use mylib\n"
                "print mylib.f1(41)\n"
            ),
        }
        em = emit_c_files(files)
        self.assertEqual(em.returncode, 0, em.stderr)
        c_src = em.stdout
        self.assertIn("akm_mylib_f1", c_src)
        self.assertNotIn("mylib_f2", c_src)
        self.assertNotIn("mylib_f3", c_src)
        self.assertNotIn("mylib_f4", c_src)
        self.assertNotIn("mylib_f5", c_src)
        self.assertNotIn("DeadStruct", c_src)
        self.assertNotIn("cos(", c_src)
        r, sz = build_and_run_files(files, small=True)
        self.assertEqual(r.returncode, 0)
        self.assertEqual(r.stdout, "42\n")
        self.assertLess(sz, 25_000)

    def test_hello_world_under_25kb_and_tree_shaken(self):
        files = {"main.ak": 'print "Hello, world!"\n'}
        em = emit_c_files(files)
        self.assertEqual(em.returncode, 0, em.stderr)
        for sym in ("ak_alloc", "ak_map_", "ak_push_", "ak_scmp_", "ak_lower", "ak_split", "ak_join", "qsort"):
            self.assertNotIn(sym, em.stdout)
        r, sz = build_and_run_files(files, small=True)
        self.assertEqual(r.returncode, 0)
        self.assertEqual(r.stdout, "Hello, world!\n")
        self.assertLess(sz, 25_000, f"Hello World too big: {sz} bytes")


class TestCoreV2(unittest.TestCase):
    def test_map_str_int_and_order_and_rehash(self):
        src = (
            "m map[str]int\n"
            'm["b"] += 1\n'
            'm["a"] += 2\n'
            'm["b"] += 4\n'
            'print "{m.len} {len(m)} {m[\"b\"]} {m[\"missing\"]} {\"a\" in m} {\"z\" in m}"\n'
            'for k, v in m print "{k}={v}"\n'
            "# Stress rehash with 200 distinct keys\n"
            "big map[int]long\n"
            "for i in 200 big[i] = long(i) * 3\n"
            "sum = 0\n"
            "for k, v in big sum += int(v) - k * 2\n"
            'print "{big.len} {sum}"\n'
        )
        r, _ = build_and_run_files({"main.ak": src})
        self.assertEqual(r.returncode, 0)
        expected_sum = sum(range(200))
        self.assertEqual(r.stdout, f"2 2 5 0 true false\nb=5\na=2\n200 {expected_sum}\n")

    def test_map_literal_fn_mutation_struct_val_and_nested_push(self):
        src = (
            "type Info\n"
            " score int\n"
            "fn add_word(m map[str]int, w str)\n"
            " m[w] += 1\n"
            'm = map[str]int{"x": 10}\n'
            'add_word(m, "x")\n'
            'add_word(m, "y")\n'
            "groups map[str][]int\n"
            'groups["evens"].push(2)\n'
            'groups["evens"].push(4)\n'
            "infos map[str]Info\n"
            'infos["a"] = Info{score: 7}\n'
            "ks = [k for k in m]\n"
            'print "{m[\"x\"]} {m[\"y\"]} {groups[\"evens\"].len} {groups[\"evens\"][1]} {infos[\"a\"].score} {ks.join(\",\")}"\n'
        )
        r, _ = build_and_run_files({"main.ak": src})
        self.assertEqual(r.returncode, 0)
        self.assertEqual(r.stdout, "11 1 2 4 7 x,y\n")

    def test_push_dynamic_all_types_and_subslice_safety(self):
        src = (
            "type Pair\n"
            " k str\n"
            " v int\n"
            "xs []int\n"
            "for i in 50 xs.push(i)\n"
            "push xs, 99\n"
            "sub = xs[1..4]\n"
            "sub.push(777)\n"
            "buf []byte\n"
            "buf.push('a')\n"
            "buf.push('r')\n"
            "buf.push('k')\n"
            "lit = \"hi\"\n"
            "lit.push('!')\n"
            "ps []Pair\n"
            'ps.push(Pair{k: "one", v: 1})\n'
            'ps.push(Pair{k: "two", v: 2})\n'
            'print "{xs.len} {xs[4]} {sub.len} {sub[3]} {buf} {str(buf)} {lit} {ps[1].k}={ps[1].v}"\n'
        )
        r, _ = build_and_run_files({"main.ak": src})
        self.assertEqual(r.returncode, 0)
        self.assertEqual(r.stdout, "51 4 4 777 ark ark hi! two=2\n")

    def test_lower_split_join_trim_str_conv(self):
        src = (
            'a = "HeLLo, WoRLD! 123"\n'
            "b = a.lower\n"
            'parts = "  one   two\\tthree\\nfour  ".split("")\n'
            'csv = "x,,y,z".split(",")\n'
            'empty_ws = "   \\t\\r\\n ".split("")\n'
            'tr = " \\t\\r\\n ok \\r\\n\\t ".trim\n'
            'print "{a}"\n'
            'print "{b}"\n'
            'print "{parts.len}:{parts.join("|")}"\n'
            'print "{csv.len}:{csv.join("-")}"\n'
            'print "{empty_ws.len}:{tr}:{str(42)}:{str(true)}:{str(3.5)}"\n'
        )
        r, _ = build_and_run_files({"main.ak": src})
        self.assertEqual(r.returncode, 0)
        self.assertEqual(
            r.stdout,
            "HeLLo, WoRLD! 123\n"
            "hello, world! 123\n"
            "4:one|two|three|four\n"
            "4:x--y-z\n"
            "0:ok:42:true:3.5\n",
        )

    def test_sort_default_and_custom_comparators(self):
        src = (
            "type Word\n"
            " k str\n"
            " v int\n"
            "fn by_freq a, b = a.v > b.v or (a.v == b.v and a.k < b.k)\n"
            "fn desc_int(a int, b int) int = b - a\n"
            "nums = [5, -2, 9, 1, 5, 0]\n"
            "nums.sort()\n"
            "reals = [3.5, -1.25, 2.0]\n"
            "sort(reals)\n"
            'strs = ["delta", "alpha", "beta", "123"]\n'
            "strs.sort()\n"
            "ws []Word\n"
            'ws.push(Word{k: "beta", v: 4})\n'
            'ws.push(Word{k: "alpha", v: 5})\n'
            'ws.push(Word{k: "123", v: 4})\n'
            "ws.sort(by_freq)\n"
            "nums2 = [1, 4, 2, 3]\n"
            "sort(nums2, desc_int)\n"
            'print "{sorted(nums)} {nums[0]} {nums[5]}"\n'
            'print "{sorted(reals)} {reals[0]:.2} {reals[2]:.2}"\n'
            'print "{strs.join(\",\")}"\n'
            'for w in ws print "{w.k} {w.v}"\n'
            'print "{nums2[0]} {nums2[3]}"\n'
        )
        r, _ = build_and_run_files({"main.ak": src})
        self.assertEqual(r.returncode, 0)
        self.assertEqual(
            r.stdout,
            "true -2 9\n"
            "true -1.25 3.50\n"
            "123,alpha,beta,delta\n"
            "alpha 5\n"
            "123 4\n"
            "beta 4\n"
            "4 1\n",
        )

    def test_map_arena_escape_rejected(self):
        src = (
            "m map[str]int\n"
            "scope\n"
            ' s = "a" + "b"\n'
            " m[s] = 1\n"
        )
        c = check_files({"main.ak": src})
        self.assertNotEqual(c.returncode, 0)
        line = c.stderr.strip().splitlines()[0]
        self.assertRegex(line, LINE_RE)
        self.assertTrue(line.startswith("M1@"))

    def test_else_block_in_value_expression(self):
        src = (
            "fn parse_pos(s str) int!\n"
            " v = int(s)?\n"
            " if v <= 0 err\n"
            " v\n"
            "fn get_at(xs []int, i int) int\n"
            " x = xs[i] else\n"
            '  print "oob"\n'
            "  ret -1\n"
            " x\n"
            'for s in ["7", "-2", "bad", "9"]\n'
            " v = parse_pos(s) else\n"
            '  print "err"\n'
            "  continue\n"
            ' print "ok={v}"\n'
            "xs = [10, 20]\n"
            'print "{get_at(xs, 1)} {get_at(xs, 5)}"\n'
        )
        r, _ = build_and_run_files({"main.ak": src})
        self.assertEqual(r.returncode, 0)
        self.assertEqual(r.stdout, "ok=7\nerr\nerr\nok=9\noob\n20 -1\n")
        # Non-exiting else block in value position must be rejected with S4
        bad = (
            "fn f() int!\n"
            " err\n"
            "x = f() else\n"
            ' print "no exit"\n'
            "print x\n"
        )
        c = check_files({"main.ak": bad})
        self.assertNotEqual(c.returncode, 0)
        line = c.stderr.strip().splitlines()[0]
        self.assertRegex(line, LINE_RE)
        self.assertTrue(line.startswith("S4@"))


if __name__ == "__main__":
    unittest.main()
