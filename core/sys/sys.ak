# core/sys: process and sockets (POSIX). Runtime: sys.c
args []str
fn listen(port int) int!
fn accept(s int) int!
fn recv(c int, b []byte) int!
fn send(c int, b []byte)!
