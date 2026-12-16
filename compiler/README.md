# compiler/ (`arkc` v0.1, Python MVP -> C99)

Python stdlib compiler for `ark` (`.ak`) targeting portable C99 (`gcc`/`clang -O3 -std=c99 -fwrapv -Wall -Wextra`).

## Usage

```bash
./compiler/ark build prog.ak -o prog        # compile to native binary (-O3)
./compiler/ark build --small prog.ak -o prog # optimize for size (-Os -s)
./compiler/ark build --no-bounds prog.ak     # disable runtime bounds traps
./compiler/ark check prog.ak                 # lex + parse + type/bounds/arena check
./compiler/ark emit-c prog.ak -o prog.c      # emit C99 only
PYTHONPATH=compiler .venv/bin/python -m arkc check prog.ak
```

## Layout

- `ark`: executable CLI wrapper (`python -m arkc`).
- `arkc/lexer.py`: indentation lexer (canonical 1-space, accepts any consistent unit, rejects mixed tab/space), line:col tokens, string interpolation.
- `arkc/parser.py`: recursive-descent parser with statement-level error recovery.
- `arkc/nodes.py`: AST dataclasses.
- `arkc/tys.py`: static type algebra.
- `arkc/core.py`: loader for `core/{mem,io,str,sys}/*.ak` signatures and tree-shaken `*.c` runtime sections.
- `arkc/checker.py`: local inference, per-call-site monomorphisation, error values (`?`/`else`), exhaustive sum-type `match`, constant bounds (`B1`/`B2`), arena escape checking (`M1`), `extern "C"` checks (`X1`).
- `arkc/codegen_c.py`: portable ISO C99 emitter with tree-shaking, arenas, slices, tagged unions, error values, `finally` cleanups, and `extern "C"`.
- `arkc/errors.py`: single-line `<COD>@<LIN>:<COL> <msg>` diagnostic type (codes in `spec/errors.md`).
- `tests/`: automated `unittest` suite (`PYTHONPATH=compiler .venv/bin/python -m unittest discover -s compiler/tests -v`).
