#include <ctype.h>
#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static int cmp_double(const void *a, const void *b) {
    double da = *(const double *)a;
    double db = *(const double *)b;
    if (da < db) return -1;
    if (da > db) return 1;
    return 0;
}

int main(int argc, char **argv) {
    if (argc < 2) {
        fprintf(stderr, "Usage: %s <input_file>\n", argc > 0 ? argv[0] : "stats");
        return 1;
    }

    FILE *fp = fopen(argv[1], "r");
    if (!fp) {
        fprintf(stderr, "Error opening file '%s': %s\n", argv[1], strerror(errno));
        return 1;
    }

    size_t cap = 64;
    size_t n = 0;
    double *vals = malloc(cap * sizeof(double));
    if (!vals) {
        fclose(fp);
        fprintf(stderr, "Memory allocation failed\n");
        return 1;
    }

    char *line = NULL;
    size_t line_cap = 0;
    ssize_t line_len;

    while ((line_len = getline(&line, &line_cap, fp)) != -1) {
        char *start = line;
        while (*start && isspace((unsigned char)*start)) {
            start++;
        }
        if (*start == '\0') {
            continue;
        }

        char *end = start + strlen(start);
        while (end > start && isspace((unsigned char)*(end - 1))) {
            end--;
        }
        *end = '\0';

        errno = 0;
        char *parse_end = NULL;
        double v = strtod(start, &parse_end);
        if (errno != 0 || parse_end == start || *parse_end != '\0') {
            fprintf(stderr, "Invalid number: '%s'\n", start);
            free(line);
            free(vals);
            fclose(fp);
            return 1;
        }

        if (n == cap) {
            cap *= 2;
            double *tmp = realloc(vals, cap * sizeof(double));
            if (!tmp) {
                free(line);
                free(vals);
                fclose(fp);
                fprintf(stderr, "Memory reallocation failed\n");
                return 1;
            }
            vals = tmp;
        }
        vals[n++] = v;
    }

    free(line);
    fclose(fp);

    if (n == 0) {
        free(vals);
        fprintf(stderr, "No numbers found in input file\n");
        return 1;
    }

    double min_val = vals[0];
    double max_val = vals[0];
    double sum = 0.0;
    for (size_t i = 0; i < n; i++) {
        if (vals[i] < min_val) min_val = vals[i];
        if (vals[i] > max_val) max_val = vals[i];
        sum += vals[i];
    }
    double mean = sum / (double)n;

    qsort(vals, n, sizeof(double), cmp_double);
    double median;
    if (n % 2 == 1) {
        median = vals[n / 2];
    } else {
        median = 0.5 * (vals[n / 2 - 1] + vals[n / 2]);
    }

    printf("n=%zu min=%.2f max=%.2f mean=%.2f median=%.2f\n",
           n, min_val, max_val, mean, median);

    free(vals);
    return 0;
}
