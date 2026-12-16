#include <ctype.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef struct {
    char *cat;
    double sum;
    int cnt;
} Agg;

static char *trim(char *s) {
    while (*s && isspace((unsigned char)*s)) s++;
    size_t n = strlen(s);
    while (n > 0 && isspace((unsigned char)s[n - 1])) s[--n] = '\0';
    return s;
}

static int cmp_agg(const void *a, const void *b) {
    return strcmp(((const Agg *)a)->cat, ((const Agg *)b)->cat);
}

int main(int argc, char **argv) {
    if (argc < 2) {
        fprintf(stderr, "usage: csv_agg <file>\n");
        return 1;
    }
    FILE *f = fopen(argv[1], "r");
    if (!f) return 1;
    Agg *aggs = NULL;
    size_t len = 0, cap = 0;
    char *line = NULL;
    size_t lcap = 0;
    int first = 1;
    double tot_sum = 0.0;
    int tot_cnt = 0;
    while (getline(&line, &lcap, f) != -1) {
        if (first) { first = 0; continue; }
        char *l = trim(line);
        if (!*l) continue;
        char *c1 = strchr(l, ',');
        if (!c1) { free(line); fclose(f); return 1; }
        char *c2 = strchr(c1 + 1, ',');
        if (!c2) { free(line); fclose(f); return 1; }
        *c2 = '\0';
        char *cat = trim(c1 + 1);
        double amt = strtod(trim(c2 + 1), NULL);
        tot_sum += amt;
        tot_cnt++;
        int found = 0;
        for (size_t i = 0; i < len; i++) {
            if (strcmp(aggs[i].cat, cat) == 0) {
                aggs[i].sum += amt;
                aggs[i].cnt++;
                found = 1;
                break;
            }
        }
        if (!found) {
            if (len == cap) {
                cap = cap ? cap * 2 : 16;
                aggs = realloc(aggs, cap * sizeof(Agg));
            }
            aggs[len++] = (Agg){strdup(cat), amt, 1};
        }
    }
    free(line);
    fclose(f);
    qsort(aggs, len, sizeof(Agg), cmp_agg);
    for (size_t i = 0; i < len; i++) {
        printf("%s: count=%d sum=%.2f avg=%.2f\n",
               aggs[i].cat, aggs[i].cnt, aggs[i].sum, aggs[i].sum / aggs[i].cnt);
        free(aggs[i].cat);
    }
    printf("TOTAL: count=%d sum=%.2f\n", tot_cnt, tot_sum);
    free(aggs);
    return 0;
}
