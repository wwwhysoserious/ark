import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from arkc import __main__ as cli

ROOT = Path(__file__).resolve().parent.parent.parent
ARK = str(ROOT / "compiler" / "ark")
LINE_RE = re.compile(r"^[A-Z]+\d*@\d+:\d+ .+$")

# 12 invalid ark programs with their exact expected 1-line diagnostics
INVALID_CASES = [
    ("type_mismatch", 'fn f\n n int = "a"\n n\nf()\n', "E2@2:10 want int got str"),
    ("undefined_name", "fn f\n count\nf()\n", "E1@2:2 undefined count"),
    ("wrong_args", "fn add a, b\n a + b\nfn f\n add(1)\nf()\n", "E3@4:2 want 2 args got 1"),
    ("unhandled_error", 'read("x")\n', "E8@1:1 unhandled error: use ? or else"),
    ("try_non_fallible", "fn f = 1\nx = f()?\n", "E9@2:8 ? needs a fallible call"),
    ("oob_index", "a [3]int\nx = a[3]\n", "B1@2:7 index 3 >= len 3"),
    ("neg_index", "a [3]int\nx = a[-1]\n", "B1@2:7 index -1 < 0"),
    ("inverted_slice", "a [3]int\ns = a[2..1]\n", "B2@2:6 slice 2..1 is inverted"),
    ("arena_escape", "x []int\nscope\n x = new [4]int\n", "M1@3:6 escape: value does not outlive its scope"),
    ("use_before_declare", "y = x + 1\nx = 2\n", "E15@1:5 x used before declaration"),
    ("non_exhaustive_match", "type T = A int | B str\nt = A(1)\nmatch t\n A x: print x\n", "E12@3:1 match not exhaustive: missing B"),
    ("mixed_indent", "if true\n\t print 1\n", "S3@2:1 mixed tab/space indent"),
    ("implicit_plus_eq", "totl += 1\n", "E1@1:1 undefined totl"),
    ("bad_extern_abi", 'extern "Rust"\n fn foo(x int) int\n', 'X1@1:1 unknown extern abi "Rust"'),
]


class TestErrors(unittest.TestCase):
    def test_14_invalid_programs_exact_one_line_errors(self):
        with tempfile.TemporaryDirectory(prefix="arkerr_") as td:
            td = Path(td)
            for name, src, expected in INVALID_CASES:
                p = td / f"{name}.ak"
                p.write_text(src)
                r = subprocess.run([ARK, "check", str(p)], capture_output=True, text=True)
                self.assertNotEqual(r.returncode, 0, f"{name} unexpectedly succeeded")
                self.assertEqual(r.stdout, "", f"{name} wrote to stdout")
                lines = r.stderr.strip().splitlines()
                self.assertEqual(len(lines), 1, f"{name} expected 1 line, got: {r.stderr!r}")
                self.assertRegex(lines[0], LINE_RE, name)
                self.assertNotIn("Traceback", r.stderr)
                self.assertEqual(lines[0], expected, f"{name}: got {lines[0]!r}")

    def test_missing_file_error_format(self):
        r = subprocess.run([ARK, "check", "/nonexistent/nope.ak"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 1)
        self.assertEqual(r.stderr.strip(), "I1@0:0 cannot read /nonexistent/nope.ak")

    def test_ice_format_no_traceback(self):
        with tempfile.TemporaryDirectory(prefix="arkerr_") as td:
            p = Path(td) / "ok.ak"
            p.write_text("print 1\n")
            with mock.patch.object(cli, "compile_to_c", side_effect=RuntimeError("boom")):
                import io
                buf = io.StringIO()
                with mock.patch.object(sys, "stderr", buf):
                    rc = cli.main(["check", str(p)])
            self.assertEqual(rc, 2)
            out = buf.getvalue().strip()
            self.assertEqual(out, "ICE@0:0 RuntimeError: boom")
            self.assertNotIn("Traceback", out)


if __name__ == "__main__":
    unittest.main()
