import unittest
from arkc import compile_to_c
from arkc.errors import CompileError
from arkc.parser import MultiError


def check_err(src):
    try:
        compile_to_c(src, "<test>")
    except MultiError as e:
        return e.errors
    except CompileError as e:
        return [e]
    return []


class TestChecker(unittest.TestCase):
    def assertErr(self, src, code, line=None, col=None):
        errs = check_err(src)
        self.assertTrue(errs, f"expected error {code}, got none")
        e = errs[0]
        self.assertEqual(e.code, code, f"got {e}")
        if line is not None:
            self.assertEqual(e.line, line, f"got {e}")
        if col is not None:
            self.assertEqual(e.col, col, f"got {e}")
        return e

    def test_type_mismatch(self):
        self.assertErr('fn f\n n int = "a"\n n\nf()\n', "E2", 2, 10)

    def test_undefined_name(self):
        self.assertErr("fn f\n count\nf()\n", "E1", 2, 2)

    def test_wrong_args(self):
        self.assertErr("fn add a, b\n a + b\nfn f\n add(1)\nf()\n", "E3", 4, 2)

    def test_no_implicit_decl_on_compound_assign(self):
        self.assertErr("totl += 1\n", "E1", 1, 1)

    def test_use_before_declare(self):
        self.assertErr("y = x + 1\nx = 2\n", "E15", 1, 5)

    def test_unhandled_error_and_spurious_try(self):
        self.assertErr('read("x")\n', "E8", 1, 1)
        self.assertErr("fn f = 1\nx = f()?\n", "E9", 2, 8)

    def test_constant_bounds_index_and_slice(self):
        self.assertErr("a [3]int\nx = a[3]\n", "B1", 2, 7)
        self.assertErr("a [3]int\nx = a[-1]\n", "B1", 2, 7)
        self.assertErr("a [3]int\ns = a[2..1]\n", "B2", 2, 6)
        self.assertErr("a [3]int\ns = a[0..4]\n", "B2", 2, 6)
        self.assertErr('x = "hi"[2]\n', "B1", 1, 10)

    def test_arena_escape_rules(self):
        # ambient scope escaping to outer variable
        self.assertErr("x []int\nscope\n x = new [4]int\n", "M1", 3, 6)
        # named scope escaping to outer variable
        self.assertErr("x []int\nscope a\n x = new [4]int in a\n", "M1", 3, 6)
        # returning scope allocation from untyped fn
        self.assertErr("fn f\n scope\n  ret new [4]int\nf()\n", "M1", 3, 7)
        # returning scope allocation from typed fn
        self.assertErr("fn f() []int\n scope\n  ret new [4]int\nf()\n", "M1", 3, 7)
        # storing scope data into outer struct via callee effect
        src = (
            "type Box\n s []int\n"
            "fn put b\n b.s = new [2]int\n"
            "b = Box{}\n"
            "scope\n put(b)\n"
        )
        self.assertErr(src, "M1", 7, 6)

    def test_valid_scope_usage_passes(self):
        src = (
            "scope a\n"
            " xs = new [4]int in a\n"
            " xs[0] = 7\n"
            " print xs[0]\n"
        )
        self.assertEqual(check_err(src), [])

    def test_sum_match_exhaustiveness(self):
        src = "type T = A int | B str\nt = A(1)\nmatch t\n A x: print x\n"
        self.assertErr(src, "E12", 3, 1)

    def test_break_continue_outside_loop(self):
        self.assertErr("break\n", "E14", 1, 1)
        self.assertErr("continue\n", "E14", 1, 1)

    def test_duplicate_declarations(self):
        self.assertErr("fn f = 1\nfn f = 2\n", "E4", 2, 4)
        self.assertErr("x int\nx int\n", "E4", 2, 1)

    def test_extern_checks(self):
        self.assertErr('extern "Rust"\n fn f(x int) int\n', "X1", 1, 1)
        self.assertErr('extern "C"\n fn f(x) int\n', "X1", 2, 7)
        self.assertErr('type S\n x int\nextern "C"\n fn f(s S) int\n', "X1", 4, 7)
        self.assertErr('extern "C"\n fn f(x []int) int\n', "X1", 2, 7)  # slices have no C ABI mapping


if __name__ == "__main__":
    unittest.main()
