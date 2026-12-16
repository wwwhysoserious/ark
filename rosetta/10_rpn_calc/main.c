#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static int eval_rpn(const char *line, int64_t *out) {
    int64_t *st = NULL;
    size_t len = 0, cap = 0;
    char *copy = strdup(line);
    if (!copy) return 0;
    char *save = NULL;
    for (char *tok = strtok_r(copy, " \t\r\n", &save); tok; tok = strtok_r(NULL, " \t\r\n", &save)) {
        if (strcmp(tok, "+") == 0 || strcmp(tok, "-") == 0 ||
            strcmp(tok, "*") == 0 || strcmp(tok, "/") == 0) {
            if (len < 2) { free(st); free(copy); return 0; }
            int64_t b = st[--len], a = st[--len], r = 0;
            if (tok[0] == '+') r = a + b;
            else if (tok[0] == '-') r = a - b;
            else if (tok[0] == '*') r = a * b;
            else {
                if (b == 0) { free(st); free(copy); return 0; }
                r = a / b;
            }
            st[len++] = r;
        } else if (strcmp(tok, "dup") == 0) {
            if (len < 1) { free(st); free(copy); return 0; }
            if (len == cap) { cap = cap ? cap * 2 : 16; st = realloc(st, cap * sizeof(int64_t)); }
            st[len] = st[len - 1];
            len++;
        } else if (strcmp(tok, "swap") == 0) {
            if (len < 2) { free(st); free(copy); return 0; }
            int64_t tmp = st[len - 1];
            st[len - 1] = st[len - 2];
            st[len - 2] = tmp;
        } else {
            char *end = NULL;
            long long v = strtoll(tok, &end, 10);
            if (end == tok || *end != '\0') { free(st); free(copy); return 0; }
            if (len == cap) { cap = cap ? cap * 2 : 16; st = realloc(st, cap * sizeof(int64_t)); }
            st[len++] = (int64_t)v;
        }
    }
    int ok = (len == 1);
    if (ok) *out = st[0];
    free(st);
    free(copy);
    return ok;
}

int main(int argc, char **argv) {
    if (argc < 2) {
        fprintf(stderr, "usage: rpn <file>\n");
        return 1;
    }
    FILE *f = fopen(argv[1], "r");
    if (!f) return 1;
    char *line = NULL;
    size_t cap = 0;
    while (getline(&line, &cap, f) != -1) {
        char *p = line;
        while (*p == ' ' || *p == '\t' || *p == '\r' || *p == '\n') p++;
        if (!*p) continue;
        int64_t val = 0;
        if (eval_rpn(p, &val)) printf("OK %lld\n", (long long)val);
        else printf("ERR\n");
    }
    free(line);
    fclose(f);
    return 0;
}
