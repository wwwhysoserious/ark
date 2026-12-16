# iter12 (error format; no change in A)
Projected ark diagnostics shortened: `E2@2:2 want int got str` (36 -> 31 tokens over the 3 shared classes; numeric-only codes would give 28, kept `E` for greppability). Fix-it text inside the message was measured and REJECTED (+22 tokens over 3 errors, more than the cycle it could save; belongs in an opt-in `ark fix`). A and B unchanged; the session model (benchmarks/SESSION.md) uses it.
Stopped here: remaining candidates are formatting (language-neutral, see levers2.txt) or cost more than they save (span/max/implicit declare/negative index).
