# Chapter 1: Hello, world and program layout

This chapter shows what an `ark` program looks like on the page: how lines are grouped, where comments go, and why a program that is just a list of statements is already a complete program.

## Your first program

```ark
print "hello, world"
```

```output
hello, world
```

That is the whole program. There is no `main`, no `import`, no semicolon. Save it as `hello.ak` and run:

```bash
ark build --werror hello.ak -o hello
./hello
```

`ark build` translates the program to C99, calls `gcc` or `clang`, and writes a native executable. `--werror` makes the build fail if the C compiler prints even one warning; every example in this book is built that way.

> `ark` has no `run` command and no interpreter. You always build, then execute the binary.

## Statements and lines

One statement per line. A statement ends where the line ends, so there is no `;` (a semicolon is a lexical error, `S1`). A statement cannot be split across lines either:

```ark
x = 40
y = 2
print x + y
```

```output
42
```

Everything you see at the left margin is a *top-level* statement. They run from top to bottom, in order.

## Indentation is the only block syntax

A block (the body of an `if`, a loop, a function) is a run of lines indented one level deeper than its header. `ark` has no `{}` and no `begin/end`.

```ark
n = 3
if n > 2
 print "bigger than two"
 print "still inside the if"
print "outside the if"
```

```output
bigger than two
still inside the if
outside the if
```

The canonical indent is **exactly one space per level**. The lexer is more relaxed than that: it accepts any *consistent* unit (two spaces, four spaces, one tab), but you must never mix tabs and spaces, and a block may only go one level deeper than its parent. Programs written by tools and by this book use one space because it is the cheapest in tokens (see the side box below); a human is free to prefer more.

```ark
if true
    print "four spaces work too"
    if true
        print "as long as every level is consistent"
```

```output
four spaces work too
as long as every level is consistent
```

Breaking the rules gives an `S3` error. Here a block starts with a tab and then continues with a space:

```ark-error
if true
	 print "mixed"
```

```error
S3@2:1 mixed tab/space indent
```

Jumping two levels at once is also an `S3` (here the unit is one space, and the last line has three):

```ark-error
if true
 print "level 1"
   print "level 3"
```

```error
S3@3:1 indent jumps more than one level
```

A line that does not line up with the unit established so far is `inconsistent indent` (here the unit is two spaces and the last line has three):

```ark-error
if true
  print "level 1 = two spaces"
   print "three spaces"
```

```error
S3@3:1 inconsistent indent
```

And an indented line with no header above it is rejected:

```ark-error
x = 1
 y = 2
```

```error
S3@2:2 unexpected indent
S3@4:1 unexpected indent
```

(The second line of that output is a known quirk of error recovery: the compiler reports a second, phantom position. See [Pitfalls](18_pitfalls_and_limits.md).)

> **Token tip.** One space per level costs fewer BPE tokens than tabs, two or four spaces, or braces. That is the only reason it is canonical; it has no effect on semantics.

## Comments

`#` starts a comment that runs to the end of the line. It can sit on its own line or after a statement. Inside a string literal `#` is just a character.

```ark
# a full-line comment
x = 1 # a trailing comment
print "x is {x}" # interpolation is covered in chapter 3
print "# this is not a comment"
```

```output
x is 1
# this is not a comment
```

There are no block comments. Comment out several lines by prefixing each with `#`.

## Inline bodies

When the body of a header is a *single simple statement* you may keep it on the same line:

```ark
n = 5
if n > 3 print "big"
for i in 3 print i
while n > 3 n--
print n
```

```output
big
0
1
2
3
```

Anything that needs two statements needs a block. Blocks and inline bodies are explained further in [chapter 5](05_control_flow.md).

## The program is its top-level statements

In the entry file, the top-level statements *are* the program. The compiler wraps them in a hidden `main` for you. Definitions (`fn`, `type`, `use`, `extern`) can sit between them; they are not executed, they only declare.

```ark
total = 0

fn bump n
 total += n

bump 5
bump 6
print total
```

```output
11
```

A function sees the top-level variables declared **above** it. A function that refers to a variable declared below it is an error, because the name does not exist yet:

```ark-error
fn show = g
g = 5
print show()
```

```error
E1@1:11 undefined g
E2@3:7 want value got void
```

(The second line is a follow-on error from the first.)

## Command-line arguments

`args` is a built-in `[]str`. `args[0]` is the program name, `args[1]` the first real argument. `args.len` is therefore one more than the number of arguments.

```ark
# args: alpha beta
print args.len
print args[1]
print args[2]
```

```output
3
alpha
beta
```

Indexing past the end is a runtime trap, not a silent bug ([chapter 9](09_errors.md) shows how to handle it):

```ark
# args:
n = int(args[1]) else 10
print n
```

```output
10
```

## Exit status

The program ends when the last top-level statement finishes (status 0). Two statements end it earlier:

- `ret N` at top level exits with status `N`.
- `err` exits with status 1; `err "message"` first prints the message to standard error.

```ark
# exit: 3
print "before"
ret 3
print "never printed"
```

```output
before
```

```ark
# exit: 1
print "start"
err "something went wrong"
```

```output
start
```

```stderr
something went wrong
```

Because top-level code is the implicit `main`, the operators `?` and `err` work there too: a failure that reaches the top level simply exits with status 1. Chapter 9 covers this in depth.

## Reading input

`ark` v0.2 has no `stdin` function. A program reads a *file* with `read(path)`. The path usually comes from `args`:

```ark-data in.txt
alpha
beta
gamma
```

```ark
# args: in.txt
text = read(args[1])?
print text.lines.len
```

```output
3
```

(`read` needs a regular file. `./prog < in.txt` works through `/dev/stdin`, but a pipe does not.) The trailing `?` is explained in [chapter 9](09_errors.md).

## Common mistakes

> **Common mistakes**
>
> - **Ending a line with `;`.** There is no statement terminator. You get `S1@1:6 bad char ';'`.
> - **Using `{ }` for blocks.** Braces only appear in struct literals (`Point{x: 1}`) and string interpolation (`"{x}"`).
> - **Indenting a line that has no header above it.** That is `S3 unexpected indent`.
> - **Mixing a tab and a space in the same indent.** `S3 mixed tab/space indent`. Configure your editor to insert spaces and keep one unit per file.
> - **Expecting `ark run`.** Use `ark build ... -o prog && ./prog`.
> - **Expecting `args[0]` to be the first argument.** It is the program name.
> - **Putting a function after the statement that uses a top-level variable it needs.** Declare globals above the functions that read them.

## Exercises

1. Write a program that prints your name on one line and a greeting on the next, using one variable for the name.
2. Write a program that prints the number of command-line arguments it was given (not counting the program name).
3. Write a program that exits with status 4 after printing `done`.

<details>
<summary>Solutions</summary>

**1.**

```ark
name = "Ada"
print name
print "Hello, {name}!"
```

```output
Ada
Hello, Ada!
```

**2.**

```ark
# args: a b c
print args.len - 1
```

```output
3
```

**3.**

```ark
# exit: 4
print "done"
ret 4
```

```output
done
```

</details>

---

Next: [Chapter 2: Types and variables](02_types_and_variables.md) | [Contents](README.md)
