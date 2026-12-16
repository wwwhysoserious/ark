#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef struct {
    char *k;
    int v;
} Cnt;

static int lvl_rank(const char *s) {
    if (strcmp(s, "INFO") == 0) return 1;
    if (strcmp(s, "WARN") == 0) return 2;
    if (strcmp(s, "ERROR") == 0) return 3;
    return 0;
}

static int cmp_cnt(const void *a, const void *b) {
    return strcmp(((const Cnt *)a)->k, ((const Cnt *)b)->k);
}

int main(int argc, char **argv) {
    if (argc < 3) {
        fprintf(stderr, "usage: log_filter <file> <level>\n");
        return 1;
    }
    int min_r = lvl_rank(argv[2]);
    if (!min_r) return 1;
    FILE *f = fopen(argv[1], "r");
    if (!f) return 1;
    int info_c = 0, warn_c = 0, err_c = 0;
    Cnt *svcs = NULL;
    size_t slen = 0, scap = 0;
    char *line = NULL;
    size_t lcap = 0;
    while (getline(&line, &lcap, f) != -1) {
        char *p = line;
        while (*p == ' ' || *p == '\t' || *p == '\r' || *p == '\n') p++;
        if (!*p) continue;
        char *toks[64];
        int nt = 0;
        char *save = NULL;
        for (char *t = strtok_r(p, " \t\r\n", &save); t && nt < 64; t = strtok_r(NULL, " \t\r\n", &save)) {
            toks[nt++] = t;
        }
        if (nt < 4) continue;
        const char *lvl = toks[1], *svc = toks[2];
        int r = lvl_rank(lvl);
        if (r == 1) info_c++;
        else if (r == 2) warn_c++;
        else if (r == 3) err_c++;
        if (r >= min_r) {
            printf("[%s] %s:", lvl, svc);
            for (int i = 3; i < nt; i++) printf(" %s", toks[i]);
            printf("\n");
            int found = 0;
            for (size_t i = 0; i < slen; i++) {
                if (strcmp(svcs[i].k, svc) == 0) { svcs[i].v++; found = 1; break; }
            }
            if (!found) {
                if (slen == scap) { scap = scap ? scap * 2 : 16; svcs = realloc(svcs, scap * sizeof(Cnt)); }
                svcs[slen++] = (Cnt){strdup(svc), 1};
            }
        }
    }
    free(line);
    fclose(f);
    printf("levels: INFO=%d WARN=%d ERROR=%d\n", info_c, warn_c, err_c);
    qsort(svcs, slen, sizeof(Cnt), cmp_cnt);
    printf("matched:");
    for (size_t i = 0; i < slen; i++) {
        printf(" %s=%d", svcs[i].k, svcs[i].v);
        free(svcs[i].k);
    }
    printf("\n");
    free(svcs);
    return 0;
}
