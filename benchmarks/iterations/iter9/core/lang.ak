# Equivalents (audit only, not counted in metric B): swap=mem::swap; int/real=str::parse, strtol/strtod; digit/alpha=isdigit/isalpha;
# upper=make_ascii_uppercase/toupper; sorted=slice::is_sorted; trim=str::trim; lines=str::lines; args=env::args/argv.
fn swap(a, b)  # exchange two places
fn int(x) int!  # convert; a str is parsed, error if invalid
fn real(x) real!  # convert; a str is parsed, error if invalid
fn digit(c) bool  # ASCII 0-9
fn alpha(c) bool  # ASCII letter
fn upper(b) []byte  # ASCII uppercase in place, returns b
fn trim(s) str  # strip ASCII whitespace at both ends
fn lines(s) []str  # split on \n, no copy
args []str  # program arguments, args[0] is the program
fn sorted(a) bool  # true if a is in non-decreasing order
fn alnum(c) bool  # ASCII letter or digit
