import unittest
from arkc.lexer import lex, KEYWORDS
from arkc.errors import CompileError


class TestLexer(unittest.TestCase):
    def test_one_space_indent(self):
        toks = lex("fn f x\n if x\n  ret 1\n ret 0\n")
        kinds = [t.kind for t in toks]
        self.assertEqual(kinds.count("indent"), 2)
        self.assertEqual(kinds.count("dedent"), 2)
        self.assertEqual(kinds[-1], "eof")

    def test_tab_and_two_space_indent(self):
        for unit in ("\t", "  ", "    "):
            toks = lex(f"if true\n{unit}print 1\n{unit}{unit}print 2\n")
            kinds = [t.kind for t in toks]
            self.assertEqual(kinds.count("indent"), 2)
            self.assertEqual(kinds.count("dedent"), 2)

    def test_mixed_indent_error(self):
        with self.assertRaises(CompileError) as ctx:
            lex("if true\n\t print 1\n")
        self.assertEqual(ctx.exception.code, "S3")
        self.assertEqual((ctx.exception.line, ctx.exception.col), (2, 1))

    def test_jump_indent_error(self):
        with self.assertRaises(CompileError) as ctx:
            lex("if true\n x = 1\n   y = 2\n")
        self.assertEqual(ctx.exception.code, "S3")
        self.assertEqual(ctx.exception.line, 3)

    def test_inconsistent_indent_error(self):
        with self.assertRaises(CompileError) as ctx:
            lex("if true\n  x = 1\n   y = 2\n")
        self.assertEqual(ctx.exception.code, "S3")
        self.assertEqual(ctx.exception.line, 3)

    def test_numbers_and_suffix(self):
        toks = lex("0 42 123u 3.14 1e-5\n")
        vals = [(t.kind, t.val) for t in toks if t.kind in ("int", "real")]
        self.assertEqual(vals, [
            ("int", (0, "")),
            ("int", (42, "")),
            ("int", (123, "u")),
            ("real", 3.14),
            ("real", 1e-5),
        ])

    def test_bad_number(self):
        with self.assertRaises(CompileError) as ctx:
            lex("123abc\n")
        self.assertEqual(ctx.exception.code, "S6")
        self.assertEqual((ctx.exception.line, ctx.exception.col), (1, 1))

    def test_string_interpolation_and_escapes(self):
        toks = lex('"a={x + 1} b={y:.2} \\{lit}"\n')
        st = [t for t in toks if t.kind == "str"][0]
        self.assertEqual(st.val[0], b"a=")
        self.assertEqual(st.val[1].src, "x + 1")
        self.assertIsNone(st.val[1].fmt)
        self.assertEqual(st.val[2], b" b=")
        self.assertEqual(st.val[3].src, "y")
        self.assertEqual(st.val[3].fmt, ".2")
        self.assertEqual(st.val[4], b" {lit}")

    def test_unterminated_string_and_interp(self):
        with self.assertRaises(CompileError) as ctx:
            lex('"unterminated\n')
        self.assertEqual(ctx.exception.code, "S2")
        with self.assertRaises(CompileError) as ctx:
            lex('"bad {interp"\n')
        self.assertEqual(ctx.exception.code, "S2")

    def test_bad_char_and_escape(self):
        with self.assertRaises(CompileError) as ctx:
            lex("x = @\n")
        self.assertEqual(ctx.exception.code, "S1")
        self.assertEqual((ctx.exception.line, ctx.exception.col), (1, 5))
        with self.assertRaises(CompileError) as ctx:
            lex('"\\q"\n')
        self.assertEqual(ctx.exception.code, "S5")

    def test_line_col_and_or_eq(self):
        toks = lex("x or= 1\n")
        self.assertEqual([(t.kind, t.val, t.line, t.col) for t in toks[:3]], [
            ("id", "x", 1, 1),
            ("op", "or=", 1, 3),
            ("int", (1, ""), 1, 7),
        ])
        self.assertEqual(len(KEYWORDS), 33)


if __name__ == "__main__":
    unittest.main()
