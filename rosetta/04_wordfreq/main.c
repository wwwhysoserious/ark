#include <ctype.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef struct {
    char *w;
    int n;
} Word;

static int by_freq(const void *a, const void *b) {
    const Word *x = (const Word *)a, *y = (const Word *)b;
    if (x->n != y->n) return y->n - x->n;
    return strcmp(x->w, y->w);
}

int main(int argc, char **argv) {
    if (argc < 2) {
        fprintf(stderr, "usage: wordfreq <file>\n");
        return 1;
    }
    FILE *f = fopen(argv[1], "rb");
    if (!f) return 1;
    fseek(f, 0, SEEK_END);
    long sz = ftell(f);
    fseek(f, 0, SEEK_SET);
    char *txt = malloc((size_t)sz + 1);
    if (!txt) { fclose(f); return 1; }
    size_t nr = fread(txt, 1, (size_t)sz, f);
    txt[nr] = '\0';
    fclose(f);
    for (size_t i = 0; i < nr; i++) txt[i] = (char)tolower((unsigned char)txt[i]);

    Word *items = NULL;
    size_t len = 0, cap = 0;
    int total = 0;
    size_t i = 0;
    while (i < nr) {
        while (i < nr && !isalnum((unsigned char)txt[i])) i++;
        size_t st = i;
        while (i < nr && isalnum((unsigned char)txt[i])) i++;
        if (i > st) {
            size_t wl = i - st;
            total++;
            int found = 0;
            for (size_t j = 0; j < len; j++) {
                if (strlen(items[j].w) == wl && memcmp(items[j].w, txt + st, wl) == 0) {
                    items[j].n++;
                    found = 1;
                    break;
                }
            }
            if (!found) {
                if (len == cap) {
                    cap = cap ? cap * 2 : 32;
                    items = realloc(items, cap * sizeof(Word));
                }
                char *copy = malloc(wl + 1);
                memcpy(copy, txt + st, wl);
                copy[wl] = '\0';
                items[len++] = (Word){copy, 1};
            }
        }
    }
    qsort(items, len, sizeof(Word), by_freq);
    printf("total=%d unique=%zu\n", total, len);
    size_t lim = len > 5 ? 5 : len;
    for (size_t j = 0; j < lim; j++) printf("%s: %d\n", items[j].w, items[j].n);
    for (size_t j = 0; j < len; j++) free(items[j].w);
    free(items);
    free(txt);
    return 0;
}
