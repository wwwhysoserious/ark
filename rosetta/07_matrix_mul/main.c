#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>

int main(int argc, char **argv) {
    if (argc < 2) {
        fprintf(stderr, "usage: matmul <file>\n");
        return 1;
    }
    FILE *f = fopen(argv[1], "r");
    if (!f) return 1;
    int n = 0;
    if (fscanf(f, "%d", &n) != 1 || n <= 0) { fclose(f); return 1; }
    size_t nn = (size_t)n * (size_t)n;
    int64_t *a = malloc(nn * sizeof(int64_t));
    int64_t *b = malloc(nn * sizeof(int64_t));
    int64_t *c = calloc(nn, sizeof(int64_t));
    if (!a || !b || !c) { free(a); free(b); free(c); fclose(f); return 1; }
    for (size_t i = 0; i < nn; i++) {
        long long v;
        if (fscanf(f, "%lld", &v) != 1) { free(a); free(b); free(c); fclose(f); return 1; }
        a[i] = (int64_t)v;
    }
    for (size_t i = 0; i < nn; i++) {
        long long v;
        if (fscanf(f, "%lld", &v) != 1) { free(a); free(b); free(c); fclose(f); return 1; }
        b[i] = (int64_t)v;
    }
    fclose(f);
    for (int i = 0; i < n; i++) {
        for (int k = 0; k < n; k++) {
            int64_t aik = a[(size_t)i * n + k];
            for (int j = 0; j < n; j++) {
                c[(size_t)i * n + j] += aik * b[(size_t)k * n + j];
            }
        }
    }
    int64_t trace = 0;
    for (int i = 0; i < n; i++) {
        for (int j = 0; j < n; j++) {
            printf("%s%lld", j ? " " : "", (long long)c[(size_t)i * n + j]);
        }
        printf("\n");
        trace += c[(size_t)i * n + i];
    }
    printf("trace=%lld\n", (long long)trace);
    free(a);
    free(b);
    free(c);
    return 0;
}
