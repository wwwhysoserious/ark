fn main
	if args.len < 3
		err "usage: in out"
	text = read(args[1])?
	write(args[2], ["{i + 1}: {line}\n" for i, line in text.lines])?
	print("{text.lines.len} lines, {text.len} bytes")
