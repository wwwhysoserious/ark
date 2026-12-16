#include <math.h>
#include <stdio.h>
#include <stdlib.h>

static int cmp_dbl(const void *a, const void *b) {
    double x = *(const double *)a, y = *(const double *)b;
    return (x > y) - (x < y);
}

int main(int argc, char **argv) {
    if (argc < 2) {
        fprintf(stderr, "usage: stats <file>\n");
        return 1;
    }
    FILE *f = fopen(argv[1], "r");
    if (!f) return 1;
    double *xs = NULL;
    size_t n = 0, cap = 0;
    double v;
    while (fscanf(f, "%lf", &v) == 1) {
        if (n == cap) {
            cap = cap ? cap * 2 : 32;
            xs = realloc(xs, cap * sizeof(double));
        }
        xs[n++] = v;
    }
    fclose(f);
    if (n == 0) { free(xs); return 1; }
    qsort(xs, n, sizeof(double), cmp_dbl);
    double sum = 0.0;
    for (size_t i = 0; i < n; i++) sum += xs[i];
    double mean = sum / (double)n;
    double med = (n % 2 == 1) ? xs[n / 2] : (xs[n / 2 - 1] + xs[n / 2]) / 2.0;
    double vsum = 0.0;
    for (size_t i = 0; i < n; i++) {
        double d = xs[i] - mean;
        vsum += d * d;
    }
    double sd = sqrt(vsum / (double)n);
    printf("n=%zu\nmin=%.2f\nmax=%.2f\nmean=%.2f\nmedian=%.2f\nstddev=%.2f\n",
           n, xs[0], xs[n - 1], mean, med, sd);
    free(xs);
    return 0;
}
