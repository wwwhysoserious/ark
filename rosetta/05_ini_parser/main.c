#include <ctype.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef struct {
    char *k;
    char *v;
} KV;

static char *trim(char *s) {
    while (*s && isspace((unsigned char)*s)) s++;
    size_t n = strlen(s);
    while (n > 0 && isspace((unsigned char)s[n - 1])) s[--n] = '\0';
    return s;
}

int main(int argc, char **argv) {
    if (argc < 3) {
        fprintf(stderr, "usage: ini <file> <key>...\n");
        return 1;
    }
    FILE *f = fopen(argv[1], "r");
    if (!f) return 1;
    KV *cfg = NULL;
    size_t len = 0, cap = 0;
    char sec[256] = "";
    char *line = NULL;
    size_t lcap = 0;
    while (getline(&line, &lcap, f) != -1) {
        char *l = trim(line);
        if (!*l || *l == '#' || *l == ';') continue;
        size_t n = strlen(l);
        if (l[0] == '[' && l[n - 1] == ']') {
            l[n - 1] = '\0';
            snprintf(sec, sizeof(sec), "%s", trim(l + 1));
            continue;
        }
        char *eq = strchr(l, '=');
        if (!eq) continue;
        *eq = '\0';
        char *k = trim(l);
        char *v = trim(eq + 1);
        char full[512];
        if (sec[0]) snprintf(full, sizeof(full), "%s.%s", sec, k);
        else snprintf(full, sizeof(full), "%s", k);
        int found = 0;
        for (size_t i = 0; i < len; i++) {
            if (strcmp(cfg[i].k, full) == 0) {
                free(cfg[i].v);
                cfg[i].v = strdup(v);
                found = 1;
                break;
            }
        }
        if (!found) {
            if (len == cap) {
                cap = cap ? cap * 2 : 16;
                cfg = realloc(cfg, cap * sizeof(KV));
            }
            cfg[len++] = (KV){strdup(full), strdup(v)};
        }
    }
    free(line);
    fclose(f);
    for (int i = 2; i < argc; i++) {
        const char *q = argv[i];
        const char *val = NULL;
        for (size_t j = 0; j < len; j++) {
            if (strcmp(cfg[j].k, q) == 0) { val = cfg[j].v; break; }
        }
        if (val) printf("%s=%s\n", q, val);
        else printf("%s=<missing>\n", q);
    }
    for (size_t i = 0; i < len; i++) { free(cfg[i].k); free(cfg[i].v); }
    free(cfg);
    return 0;
}
