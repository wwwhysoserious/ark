#include <ctype.h>
#include <errno.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static int cmp_double(const void *a, const void *b) {
    double da = *(const double *)a;
    double db = *(const double *)b;
    if (da < db) {
        return -1;
    }
    if (da > db) {
        return 1;
    }
    return 0;
}

int main(int argc, char **argv) {
    if (argc < 2) {
        fprintf(stderr, "Usage: %s <file>\n", argc > 0 ? argv[0] : "stats");
        return 1;
    }

    FILE *fp = fopen(argv[1], "r");
    if (!fp) {
        perror("fopen");
        return 1;
    }

    double *vals = NULL;
    size_t n = 0;
    size_t cap = 0;

    char *line = NULL;
    size_t line_cap = 0;

    while (getline(&line, &line_cap, fp) != -1) {
        char *start = line;
        while (*start != '\0' && isspace((unsigned char)*start)) {
            start++;
        }

        size_t len = strlen(start);
        while (len > 0 && isspace((unsigned char)start[len - 1])) {
            start[--len] = '\0';
        }

        if (len == 0) {
            continue;
        }

        errno = 0;
        char *endptr = NULL;
        double val = strtod(start, &endptr);
        if (endptr == start || *endptr != '\0' || !isfinite(val)) {
            fprintf(stderr, "Invalid number: %s\n", start);
            free(line);
            free(vals);
            fclose(fp);
            return 1;
        }

        if (n == cap) {
            size_t new_cap = cap == 0 ? 64 : cap * 2;
            double *tmp = realloc(vals, new_cap * sizeof(*vals));
            if (!tmp) {
                fprintf(stderr, "Out of memory\n");
                free(line);
                free(vals);
                fclose(fp);
                return 1;
            }
            vals = tmp;
            cap = new_cap;
        }
        vals[n++] = val;
    }

    int read_err = ferror(fp);
    free(line);
    fclose(fp);

    if (read_err) {
        fprintf(stderr, "Error reading file\n");
        free(vals);
        return 1;
    }

    if (n == 0) {
        fprintf(stderr, "No numbers found in file\n");
        free(vals);
        return 1;
    }

    qsort(vals, n, sizeof(*vals), cmp_double);

    long double sum = 0.0L;
    for (size_t i = 0; i < n; i++) {
        sum += (long double)vals[i];
    }

    double min_val = vals[0];
    double max_val = vals[n - 1];
    double mean = (double)(sum / (long double)n);
    double median;
    if (n % 2 == 1) {
        median = vals[n / 2];
    } else {
        double lo = vals[n / 2 - 1];
        double hi = vals[n / 2];
        median = lo + 0.5 * (hi - lo);
    }

    printf("n=%zu min=%.2f max=%.2f mean=%.2f median=%.2f\n",
           n, min_val, max_val, mean, median);

    free(vals);
    return 0;
}
