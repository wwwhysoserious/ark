"""Compile errors: always one line `<COD>@<LIN>:<COL> <msg>` (codes documented in spec/errors.md)."""


class CompileError(Exception):
    def __init__(self, code, line, col, msg, src=None):
        super().__init__(msg)
        self.code, self.line, self.col, self.msg, self.src = code, line, col, msg, src

    def __str__(self):
        return f"{self.code}@{self.line}:{self.col} {self.msg}"


def err(code, node, msg):
    """Build a CompileError positioned at an AST node / token (anything with .line/.col)."""
    return CompileError(code, getattr(node, "line", 0), getattr(node, "col", 0), msg)
