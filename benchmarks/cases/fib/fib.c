#include <stdio.h>

static long memo[91];

static long fib(int n) {
    if (n < 2) return n;
    if (!memo[n]) memo[n] = fib(n - 1) + fib(n - 2);
    return memo[n];
}

int main(void) {
    int ns[] = {10, 50, 90};
    for (int i = 0; i < 3; i++) printf("fib(%d)=%ld\n", ns[i], fib(ns[i]));
    return 0;
}
