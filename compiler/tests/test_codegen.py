import socket
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
ARK = str(ROOT / "compiler" / "ark")
CASES = ROOT / "benchmarks" / "cases"


def build_and_run(src, args=None, small=False, no_bounds=False, cwd=None):
    with tempfile.TemporaryDirectory(prefix="arktest_") as td:
        td = Path(td)
        ak = td / "prog.ak"
        out = td / "prog"
        ak.write_text(src)
        cmd = [ARK, "build", "--werror", str(ak), "-o", str(out)]
        if small:
            cmd.append("--small")
        if no_bounds:
            cmd.append("--no-bounds")
        b = subprocess.run(cmd, capture_output=True, text=True)
        if b.returncode != 0:
            raise AssertionError(f"build failed: {b.stderr}\n{b.stdout}")
        size = out.stat().st_size
        r = subprocess.run([str(out), *(args or [])], capture_output=True, text=True, cwd=cwd or td)
        return r, size


class TestCodegen(unittest.TestCase):
    def test_hello_world_and_size(self):
        r, sz = build_and_run('print "Hello, world!"\n', small=True)
        self.assertEqual(r.returncode, 0)
        self.assertEqual(r.stdout, "Hello, world!\n")
        self.assertLess(sz, 50_000, f"binary too large: {sz} bytes")

    def test_tree_shaking_hello_world(self):
        with tempfile.TemporaryDirectory(prefix="arktest_") as td:
            ak = Path(td) / "hello.ak"
            ak.write_text('print "hi"\n')
            r = subprocess.run([ARK, "emit-c", str(ak)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0)
            self.assertNotIn("ak_alloc", r.stdout)
            self.assertNotIn("ak_read", r.stdout)
            self.assertNotIn("ak_lines", r.stdout)
            self.assertNotIn("ak_listen", r.stdout)
            self.assertNotIn("ak_init_args", r.stdout)

    def test_files_utility_against_c_and_size(self):
        with tempfile.TemporaryDirectory(prefix="arktest_") as td:
            td = Path(td)
            ak_bin, c_bin = td / "files_ak", td / "files_c"
            b = subprocess.run([ARK, "build", "--werror", "--small", str(CASES / "files/files.ak"), "-o", str(ak_bin)], capture_output=True, text=True)
            self.assertEqual(b.returncode, 0, b.stderr)
            self.assertLess(ak_bin.stat().st_size, 50_000)
            gc = subprocess.run(["gcc", "-O3", "-Wall", "-Wextra", str(CASES / "files/files.c"), "-o", str(c_bin)], capture_output=True, text=True)
            self.assertEqual(gc.returncode, 0, gc.stderr)
            inp = CASES / "files/in.txt"
            o_ak, o_c = td / "o_ak.txt", td / "o_c.txt"
            r_ak = subprocess.run([str(ak_bin), str(inp), str(o_ak)], capture_output=True, text=True)
            r_c = subprocess.run([str(c_bin), str(inp), str(o_c)], capture_output=True, text=True)
            self.assertEqual(r_ak.returncode, 0)
            self.assertEqual(r_ak.stdout, r_c.stdout)
            self.assertEqual(o_ak.read_text(), o_c.read_text())

    def test_extern_c_libc_and_libm(self):
        src = (
            'extern "C"\n'
            ' fn strlen(s str) ulong\n'
            ' fn puts(s str) int\n'
            'extern "C" "m"\n'
            ' fn sqrt(x real) real\n'
            'puts("from libc")\n'
            's = "ark" + "!"\n'
            'print "len={strlen(s)} sqrt={sqrt(9.0):.2}"\n'
        )
        r, _ = build_and_run(src)
        self.assertEqual(r.returncode, 0)
        self.assertEqual(r.stdout, "from libc\nlen=4 sqrt=3.00\n")

    def test_finally_and_scope_arenas(self):
        src = (
            "fn work x\n"
            " finally print 99\n"
            " scope a\n"
            "  buf = new [4]int in a\n"
            "  buf[0] = x\n"
            "  finally print buf[0]\n"
            "  if x > 0 ret x * 2\n"
            " ret 0\n"
            "print work(5)\n"
        )
        r, _ = build_and_run(src)
        self.assertEqual(r.returncode, 0)
        self.assertEqual(r.stdout, "5\n99\n10\n")

    def test_bounds_check_traps_at_runtime(self):
        src = "a = new [3]int\ni = 5\nprint a[i]\n"
        r, _ = build_and_run(src, no_bounds=False)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("index out of bounds", r.stderr)

    def test_no_bounds_flag_omits_trap_checks(self):
        with tempfile.TemporaryDirectory(prefix="arktest_") as td:
            ak = Path(td) / "b.ak"
            ak.write_text("a = new [3]int\ni = 1\nprint a[i]\n")
            r_on = subprocess.run([ARK, "emit-c", str(ak)], capture_output=True, text=True)
            r_off = subprocess.run([ARK, "emit-c", "--no-bounds", str(ak)], capture_output=True, text=True)
            self.assertIn("ak_trap", r_on.stdout)
            self.assertNotIn("index out of bounds", r_off.stdout)

    def test_all_10_benchmarks_zero_warnings_and_output_match(self):
        with tempfile.TemporaryDirectory(prefix="arktest_") as td:
            td = Path(td)
            for d in sorted(CASES.iterdir()):
                name = d.name
                ak_bin = td / f"ak_{name}"
                c_bin = td / f"c_{name}"
                b = subprocess.run([ARK, "build", "--werror", str(d / f"{name}.ak"), "-o", str(ak_bin)], capture_output=True, text=True)
                self.assertEqual(b.returncode, 0, f"{name} build failed: {b.stderr}")
                gc = subprocess.run(["gcc", "-O3", "-Wall", "-Wextra", str(d / f"{name}.c"), "-o", str(c_bin)], capture_output=True, text=True)
                self.assertEqual(gc.returncode, 0, f"{name} C build failed: {gc.stderr}")
                if name == "tcp":
                    port = 18923
                    proc = subprocess.Popen([str(ak_bin), str(port)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                    try:
                        time.sleep(0.15)
                        with socket.create_connection(("127.0.0.1", port), timeout=2) as sock:
                            sock.sendall(b"ping 123\n")
                            data = sock.recv(1024)
                        self.assertEqual(data, b"PING 123\n")
                    finally:
                        proc.terminate()
                        proc.wait(timeout=3)
                elif name == "files":
                    oa, oc = td / "fa.txt", td / "fc.txt"
                    ra = subprocess.run([str(ak_bin), str(d / "in.txt"), str(oa)], capture_output=True, text=True)
                    rc = subprocess.run([str(c_bin), str(d / "in.txt"), str(oc)], capture_output=True, text=True)
                    self.assertEqual(ra.stdout, rc.stdout, name)
                    self.assertEqual(oa.read_text(), oc.read_text(), name)
                elif name == "csv":
                    ra = subprocess.run([str(ak_bin), "data.csv"], capture_output=True, text=True, cwd=d)
                    rc = subprocess.run([str(c_bin), "data.csv"], capture_output=True, text=True, cwd=d)
                    self.assertEqual(ra.stdout, rc.stdout, name)
                else:
                    ra = subprocess.run([str(ak_bin)], capture_output=True, text=True)
                    rc = subprocess.run([str(c_bin)], capture_output=True, text=True)
                    self.assertEqual(ra.stdout, rc.stdout, name)

    def test_fixed_array_initialised_from_literal(self):
        # Regression: `b [3]int = [1,2,3]` used to emit invalid C (array assigned from a pointer).
        src = (
            'g [3]int = [4, 5, 6]\n'
            'fn f\n'
            ' b [3]int = [1, 2, 3]\n'
            ' c [3]int = b\n'
            ' c[0] = 9\n'
            ' b[0] + c[0] + b.len\n'
            'print f()\n'
            'print g[2]\n'
        )
        r, _ = build_and_run(src)
        self.assertEqual(r.returncode, 0)
        self.assertEqual(r.stdout, "13\n6\n")

    def test_payloadless_variant_in_mixed_sum_has_no_c_warning(self):
        # Regression: `End()` in a sum with payload variants emitted `(T){2}`, which warns under -Wextra --werror.
        src = (
            'type Tok = Id str | Num int | End\n'
            'fn d t\n'
            ' match t\n'
            '  Id s: print "id {s}"\n'
            '  Num n: print "num {n}"\n'
            '  End: print "end"\n'
            'd(Id("x"))\n'
            'd(End())\n'
        )
        r, _ = build_and_run(src)
        self.assertEqual(r.returncode, 0)
        self.assertEqual(r.stdout, "id x\nend\n")

    def test_ret_value_is_evaluated_before_scope_arena_is_freed(self):
        # Regression: `ret it.id` inside a scope read the struct after the arena was released.
        src = (
            'type Item\n'
            ' id int\n'
            'fn make n\n'
            ' scope\n'
            '  it = Item{id: n}\n'
            '  ret it.id\n'
            'fn tail n\n'
            ' finally print "bye"\n'
            ' n * 2\n'
            'print make(7)\n'
            'print tail(4)\n'
        )
        r, _ = build_and_run(src)
        self.assertEqual(r.returncode, 0)
        self.assertEqual(r.stdout, "7\nbye\n8\n")

    def test_push_on_str_slice_and_on_str_do_not_clash(self):
        # Regression: []str push and str/[]byte push both emitted `ak_push_str`, so using both failed in C.
        src = (
            'xs []str\n'
            'xs.push("a")\n'
            's = ""\n'
            's.push(65)\n'
            'b []byte\n'
            'b.push(66)\n'
            'print "{xs.len} {s} {b}"\n'
        )
        r, _ = build_and_run(src)
        self.assertEqual(r.returncode, 0)
        self.assertEqual(r.stdout, "1 A B\n")


if __name__ == "__main__":
    unittest.main()
