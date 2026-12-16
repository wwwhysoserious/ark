fn div_safe(a long, b long) long!
 if b == 0 err
 a / b

fn binop(op str, a long, b long) long!
 match op
  "+": ret a + b
  "-": ret a - b
  "*": ret a * b
  "/": ret div_safe(a, b)?
 err

fn eval(line str) long!
 st []long
 for tok in line.split("")
  if tok == "+" or tok == "-" or tok == "*" or tok == "/"
   if st.len < 2 err
   b = st[st.len - 1]
   a = st[st.len - 2]
   st = st[..st.len - 2]
   st.push(binop(tok, a, b)?)
  elif tok == "dup"
   if st.len < 1 err
   st.push(st[st.len - 1])
  elif tok == "swap"
   if st.len < 2 err
   swap(st[st.len - 1], st[st.len - 2])
  else
   st.push(long(tok)?)
 if st.len != 1 err
 st[0]

if args.len < 2 err "usage: rpn <file>"
for raw in read(args[1])?.lines
 l = raw.trim
 if not l continue
 v = eval(l) else
  print "ERR"
  continue
 print "OK {v}"
