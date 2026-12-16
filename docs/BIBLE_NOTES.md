# Notes on the Syntax Bible

Working notes from writing `docs/bible/`: places where the older specification text and the compiler disagree (the compiler is the source of truth, and the Bible documents what the compiler does), and compiler changes made while verifying the examples.

## Discrepancies between the specs and the compiler

| Where | Spec says | Compiler does |
|---|---|---|
| `AGENT_SPEC.md`: `match` | `else:` required on a non-sum expression | required only when `match` is used as an **expression** (`E12 match expression needs else`); a statement `match` over numbers or strings without `else:` compiles and does nothing on no match |
| `spec/DESIGN.md`: safety | "nil deref traps" | dereferencing a `nil` struct is not checked: the process dies with `SIGSEGV` |
| `spec/DESIGN.md`: division | (not stated) | integer division by a run-time zero is unchecked (`SIGILL` on x86) |
| `spec/grammar.ebnf`: `assignop` | lists `+= -= *= /= \|= &= or=` | `%=` and `^=` are also accepted |
| `spec/grammar.ebnf`: literals | `INT [ "u" ]` | hexadecimal, binary and `_` separators are not supported (`S6`) |
| `spec/grammar.ebnf`: `simple` | `ident exprs` paren-less call | the first argument cannot start with `-`, `*`, `&`, `[`, `(`-after-name or a type keyword (`int`, `real`, `str`, ...): `print real(x)` is `S4`, `print -x` is `E5` |
| `spec/grammar.ebnf`: comprehension | `[expr for idents in expr]` | the iterable cannot be followed by `if`; no filter clause (an `if` is parsed as a ternary and gives `S4`) |
| `spec/LLM_GUIDE.md`: `read(p)` | any path | a regular file only; a pipe does not work (`./prog < file` works through `/dev/stdin`) |
| module variables | "fns see earlier globals" | true within the entry file; top-level variables of imported modules are not visible to anyone, including that module's own functions |
| unreachable code | (not stated) | functions that nothing calls are never type-checked, typed or not; generic functions are checked per call |
| `lines` | "split at newline" | a `\r` immediately before `\n` is also dropped |
| `int`/`uint`/`long` parsing | "T! on failure" | no range check: `int("2147483648")` wraps; `byte` does check its range; leading white space is accepted, trailing is not |
| `real` printing | (not stated) | `%g` (six significant digits) |
| `upper(b []byte)` | "in place, no lit" | a `str`/literal argument compiles and then crashes at run time (read-only memory) |

## Compiler fixes made while writing the Bible

Each has a regression test in `compiler/tests/`.

1. **`ret expr` inside a `scope` read freed memory.** `fn f` with `scope` / `it = Item{...}` / `ret it.id` emitted the arena release **before** evaluating `it.id`. The returned expression is now evaluated into a temporary before `scope` arenas and `finally` statements run (`codegen_c.py`, `emit_return_val`; test `test_ret_value_is_evaluated_before_scope_arena_is_freed`).
2. **`[]str.push` and `str.push` in the same program did not compile.** Both generated a helper named `ak_push_str`. The byte-buffer helper is now `ak_push_bytes` (`need_push`/`_emit_push_impl`; test `test_push_on_str_slice_and_on_str_do_not_clash`).
3. **Earlier in the same effort** (kept, with tests): zero-initialised array declarations that copied from a pointer (`b [3]int = a`), and a payload-less sum variant that emitted `(T){2}` and warned under `-Wextra --werror` (`.tag = N`).

## Behaviour that is real but easy to miss

- `print x` style calls: see the paren-less rules in chapter 6.
- Some diagnostics come with one follow-on line (`E2 want value got void` after an `E1` in a function body, a phantom second `S3` for an unexpected indent). The Bible shows them exactly as printed.
- `S4` for a chained comparison reads `want expression got '<'`, not a dedicated message.
