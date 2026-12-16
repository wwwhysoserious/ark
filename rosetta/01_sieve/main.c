#include <stdio.h>
#include <stdlib.h>

int main(int argc, char **argv) {
    if (argc < 2) {
        fprintf(stderr, "usage: sieve <n>\n");
        return 1;
    }
    int n = atoi(argv[1]);
    if (n < 2) {
        printf("count=0\n");
        return 0;
    }
    unsigned char *comp = calloc((size_t)(n + 1), 1);
    if (!comp) return 1;
    for (int p = 2; p * p <= n; p++) {
        if (!comp[p]) {
            for (int j = p * p; j <= n; j += p) comp[j] = 1;
        }
    }
    int *primes = malloc((size_t)(n + 1) * sizeof(int));
    if (!primes) { free(comp); return 1; }
    int count = 0;
    for (int i = 2; i <= n; i++) {
        if (!comp[i]) primes[count++] = i;
    }
    printf("count=%d\nlast5=", count);
    int start = count > 5 ? count - 5 : 0;
    for (int i = start; i < count; i++) {
        printf("%s%d", i > start ? "," : "", primes[i]);
    }
    printf("\n");
    free(primes);
    free(comp);
    return 0;
}
