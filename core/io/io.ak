# core/io: console and files. Runtime: io.c
fn print(x)  # intrinsic: any printable value, adds \n
fn read(path str) str!
fn write(path str, parts []str)!
fn close(fd int)
