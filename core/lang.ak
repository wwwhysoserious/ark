# Equivalents (audit only, not counted in metric B): swap=mem::swap; int/real=str::parse, strtol/strtod; digit/alpha=isdigit/isalpha;
# upper=make_ascii_uppercase/toupper; sorted=slice::is_sorted; trim=str::trim; lines=str::lines; args=env::args/argv.
fn swap(a, b)
fn push(a, v)
fn int(x) int!  # parses str
fn real(x) real!  # parses str
fn digit(c) bool
fn alpha(c) bool
fn upper(b) []byte  # in place
fn lower(s) str
fn trim(s) str
fn lines(s) []str  # no copy
fn split(s, sep) []str
fn join(parts, sep) str
args []str  # [0]=program
fn sort(a)
fn sorted(a) bool
fn word(c) bool  # letter or digit
