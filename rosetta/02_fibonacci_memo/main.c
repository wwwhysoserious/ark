#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>

#define MAX_N 128

static int64_t memo[MAX_N];
static unsigned char seen[MAX_N];
static int cached = 0;

static int64_t fib(int n) {
    if (n <= 1) return n;
    if (seen[n]) return memo[n];
    int64_t v = fib(n - 1) + fib(n - 2);
    memo[n] = v;
    seen[n] = 1;
    cached++;
    return v;
}

int main(int argc, char **argv) {
    if (argc < 2) {
        fprintf(stderr, "usage: fib <file>\n");
        return 1;
    }
    FILE *f = fopen(argv[1], "r");
    if (!f) return 1;
    char line[128];
    while (fgets(line, sizeof(line), f)) {
        char *end = NULL;
        long val = strtol(line, &end, 10);
        if (end == line) continue;
        int n = (int)val;
        printf("fib(%d)=%lld\n", n, (long long)fib(n));
    }
    fclose(f);
    printf("cached=%d\n", cached);
    return 0;
}
