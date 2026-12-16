#include <ctype.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef enum { V_STR, V_NUM, V_BOOL } ValKind;

typedef struct {
    ValKind kind;
    char *s;
    int64_t n;
    int b;
} Val;

typedef struct {
    char *k;
    Val v;
} Entry;

typedef struct {
    const char *p;
} Parser;

static void skip(Parser *ps) {
    while (*ps->p && isspace((unsigned char)*ps->p)) ps->p++;
}

static int eat(Parser *ps, char c) {
    skip(ps);
    if (*ps->p != c) return 0;
    ps->p++;
    return 1;
}

static char *parse_str(Parser *ps) {
    if (!eat(ps, '"')) return NULL;
    size_t cap = 32, len = 0;
    char *buf = malloc(cap);
    while (*ps->p && *ps->p != '"') {
        if (*ps->p == '\\') {
            ps->p++;
            if (!*ps->p) { free(buf); return NULL; }
        }
        if (len + 1 >= cap) { cap *= 2; buf = realloc(buf, cap); }
        buf[len++] = *ps->p++;
    }
    if (!eat(ps, '"')) { free(buf); return NULL; }
    buf[len] = '\0';
    return buf;
}

static int parse_val(Parser *ps, Val *out) {
    skip(ps);
    char c = *ps->p;
    if (c == '"') {
        char *s = parse_str(ps);
        if (!s) return 0;
        *out = (Val){V_STR, s, 0, 0};
        return 1;
    }
    if (c == '-' || isdigit((unsigned char)c)) {
        int neg = (c == '-');
        if (neg) ps->p++;
        if (!isdigit((unsigned char)*ps->p)) return 0;
        int64_t v = 0;
        while (isdigit((unsigned char)*ps->p)) {
            v = v * 10 + (*ps->p++ - '0');
        }
        *out = (Val){V_NUM, NULL, neg ? -v : v, 0};
        return 1;
    }
    if (strncmp(ps->p, "true", 4) == 0) {
        ps->p += 4;
        *out = (Val){V_BOOL, NULL, 0, 1};
        return 1;
    }
    if (strncmp(ps->p, "false", 5) == 0) {
        ps->p += 5;
        *out = (Val){V_BOOL, NULL, 0, 0};
        return 1;
    }
    return 0;
}

int main(int argc, char **argv) {
    if (argc < 3) {
        fprintf(stderr, "usage: json_kv <file> <key>...\n");
        return 1;
    }
    FILE *f = fopen(argv[1], "rb");
    if (!f) return 1;
    fseek(f, 0, SEEK_END);
    long sz = ftell(f);
    fseek(f, 0, SEEK_SET);
    char *src = malloc((size_t)sz + 1);
    size_t nr = fread(src, 1, (size_t)sz, f);
    src[nr] = '\0';
    fclose(f);

    Parser ps = {src};
    Entry *entries = NULL;
    size_t len = 0, cap = 0;
    if (!eat(&ps, '{')) { free(src); return 1; }
    skip(&ps);
    if (*ps.p != '}') {
        for (;;) {
            char *k = parse_str(&ps);
            Val v;
            if (!k || !eat(&ps, ':') || !parse_val(&ps, &v)) { free(k); free(src); return 1; }
            if (len == cap) { cap = cap ? cap * 2 : 16; entries = realloc(entries, cap * sizeof(Entry)); }
            entries[len++] = (Entry){k, v};
            skip(&ps);
            if (*ps.p != ',') break;
            ps.p++;
        }
    }
    if (!eat(&ps, '}')) { free(src); return 1; }

    for (int i = 2; i < argc; i++) {
        const char *q = argv[i];
        int found = 0;
        for (size_t j = 0; j < len; j++) {
            if (strcmp(entries[j].k, q) == 0) {
                Val *v = &entries[j].v;
                if (v->kind == V_STR) printf("%s: str=%s\n", q, v->s);
                else if (v->kind == V_NUM) printf("%s: num=%lld\n", q, (long long)v->n);
                else printf("%s: bool=%s\n", q, v->b ? "true" : "false");
                found = 1;
                break;
            }
        }
        if (!found) printf("%s: <missing>\n", q);
    }
    for (size_t i = 0; i < len; i++) {
        free(entries[i].k);
        if (entries[i].v.kind == V_STR) free(entries[i].v.s);
    }
    free(entries);
    free(src);
    return 0;
}
