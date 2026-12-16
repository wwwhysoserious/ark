import unittest
from arkc import nodes as A
from arkc.parser import parse, MultiError


class TestParser(unittest.TestCase):
    def test_fn_forms(self):
        prog = parse("fn id x = x\nfn add(a int, b int = 1) int\n ret a + b\n")
        self.assertEqual(len(prog.items), 2)
        self.assertIsInstance(prog.items[0], A.FnDef)
        self.assertEqual(prog.items[0].name, "id")
        self.assertEqual(len(prog.items[1].params), 2)
        self.assertIsNotNone(prog.items[1].params[1].default)

    def test_types_struct_and_sum(self):
        src = "type Point\n x, y int\ntype Tok = Id str | Num int | End\n"
        prog = parse(src)
        self.assertEqual(len(prog.items), 2)
        self.assertEqual([f[0] for f in prog.items[0].fields], ["x", "y"])
        self.assertEqual([v[0] for v in prog.items[1].variants], ["Id", "Num", "End"])

    def test_extern_with_libs(self):
        src = 'extern "C" "m"\n fn sqrt(x real) real\n'
        prog = parse(src)
        ex = prog.items[0]
        self.assertIsInstance(ex, A.Extern)
        self.assertEqual(ex.abi, "C")
        self.assertEqual(ex.libs, ["m"])
        self.assertEqual(ex.sigs[0].name, "sqrt")

    def test_control_flow_and_comprehensions(self):
        src = (
            "xs = [i * 2 for i in 0..5]\n"
            "for i, v in xs\n"
            " if v > 4 break\n"
            " elif v == 2 continue\n"
            " else print v\n"
            "scope a\n"
            " finally print 0\n"
            " p = new int in a\n"
        )
        prog = parse(src)
        self.assertEqual(len(prog.stmts), 3)
        self.assertIsInstance(prog.stmts[0].values[0], A.Comp)
        self.assertIsInstance(prog.stmts[1], A.For)
        self.assertIsInstance(prog.stmts[2], A.ScopeS)
        self.assertEqual(prog.stmts[2].name, "a")

    def test_match_stmt_and_expr(self):
        src = (
            "x = match 1\n"
            " 1: 10\n"
            " else: 20\n"
            "match x\n"
            " 10: print 1\n"
            " else: print 0\n"
        )
        prog = parse(src)
        self.assertIsInstance(prog.stmts[0].values[0], A.MatchE)
        self.assertIsInstance(prog.stmts[1], A.MatchS)

    def test_error_recovery_reports_multiple(self):
        src = "x = (1 + 2\ny = [1, 2\n"
        with self.assertRaises(MultiError) as ctx:
            parse(src)
        self.assertGreaterEqual(len(ctx.exception.errors), 2)
        self.assertTrue(all(e.code == "S4" for e in ctx.exception.errors))

    def test_inline_else_and_try(self):
        src = 'x = read("a")?\ny = int("1") else 0\nread("b") else\n print 1\n'
        prog = parse(src)
        self.assertIsInstance(prog.stmts[0].values[0], A.Try)
        self.assertIsInstance(prog.stmts[1].values[0], A.Else)
        self.assertIsInstance(prog.stmts[2], A.ElseBlock)


if __name__ == "__main__":
    unittest.main()
