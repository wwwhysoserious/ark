#include <ctype.h>
#include <stdio.h>
#include <stdlib.h>

typedef struct {
    int k;
    const char *p;
    int n;
    long v;
} Tok;

static int lex(const char *s, Tok *out) {
    int n = 0;
    while (*s) {
        const char *b = s;
        if (isspace((unsigned char)*s)) {
            s++;
        } else if (isalpha((unsigned char)*s)) {
            while (isalnum((unsigned char)*s)) s++;
            out[n++] = (Tok){0, b, (int)(s - b), 0};
        } else if (isdigit((unsigned char)*s)) {
            long v = strtol(s, (char **)&s, 10);
            out[n++] = (Tok){1, b, 0, v};
        } else {
            s++;
            out[n++] = (Tok){2, b, 1, 0};
        }
    }
    return n;
}

int main(void) {
    Tok t[64];
    int n = lex("let x1 = 42 + y*(7-3)", t);
    for (int i = 0; i < n; i++) {
        if (t[i].k == 0) printf("id %.*s\n", t[i].n, t[i].p);
        else if (t[i].k == 1) printf("num %ld\n", t[i].v);
        else printf("op %.*s\n", t[i].n, t[i].p);
    }
    return 0;
}
