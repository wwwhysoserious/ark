fn header(title str) str = "== {title} =="

fn row(idx int, text str) str = "{idx}. {text}"

fn footer(n int) str = "-- total: {n} --"

fn box_unused(s str) str = "[{s}]"
