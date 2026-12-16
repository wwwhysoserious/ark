# core/str: bytes, strings, parsing. Runtime: str.c
fn int(x) int!  # intrinsic conversion; str is parsed
fn real(x) real!  # intrinsic conversion; str is parsed
fn str(x) str  # intrinsic conversion to str
fn digit(c byte) bool
fn alpha(c byte) bool
fn word(c byte) bool
fn upper(b []byte) []byte
fn lower(s str) str
fn trim(s str) str
fn lines(s str) []str
fn split(s str, sep str) []str
fn join(parts []str, sep str) str
fn sort(a)  # intrinsic: in-place ascending sort or custom cmp
fn sorted(a) bool  # intrinsic: any slice of numbers or strs
fn len(x) long  # intrinsic, same as x.len
