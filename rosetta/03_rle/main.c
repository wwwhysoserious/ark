#include <ctype.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef struct {
    char *data;
    size_t len, cap;
} Buf;

static void buf_push(Buf *b, char c) {
    if (b->len + 1 >= b->cap) {
        b->cap = b->cap ? b->cap * 2 : 64;
        b->data = realloc(b->data, b->cap);
    }
    b->data[b->len++] = c;
    b->data[b->len] = '\0';
}

static char *encode(const char *s) {
    Buf b = {NULL, 0, 0};
    buf_push(&b, '\0');
    b.len = 0;
    size_t n = strlen(s), i = 0;
    while (i < n) {
        char c = s[i];
        size_t run = 1;
        while (i + run < n && s[i + run] == c) run++;
        char num[32];
        int k = snprintf(num, sizeof(num), "%zu", run);
        for (int j = 0; j < k; j++) buf_push(&b, num[j]);
        buf_push(&b, c);
        i += run;
    }
    return b.data;
}

static char *decode(const char *s) {
    Buf b = {NULL, 0, 0};
    buf_push(&b, '\0');
    b.len = 0;
    size_t n = strlen(s), i = 0;
    while (i < n) {
        size_t cnt = 0;
        while (i < n && isdigit((unsigned char)s[i])) {
            cnt = cnt * 10 + (size_t)(s[i] - '0');
            i++;
        }
        if (i >= n || cnt == 0) { free(b.data); return NULL; }
        char c = s[i++];
        for (size_t k = 0; k < cnt; k++) buf_push(&b, c);
    }
    return b.data;
}

int main(int argc, char **argv) {
    if (argc < 2) {
        fprintf(stderr, "usage: rle <file>\n");
        return 1;
    }
    FILE *f = fopen(argv[1], "r");
    if (!f) return 1;
    char *line = NULL;
    size_t cap = 0;
    ssize_t len;
    size_t raw_tot = 0, enc_tot = 0;
    while ((len = getline(&line, &cap, f)) != -1) {
        while (len > 0 && (line[len - 1] == '\n' || line[len - 1] == '\r')) line[--len] = '\0';
        char *enc = encode(line);
        char *dec = decode(enc);
        if (!dec) { free(enc); free(line); fclose(f); return 1; }
        raw_tot += (size_t)len;
        enc_tot += strlen(enc);
        printf("%s ok=%s\n", enc, strcmp(dec, line) == 0 ? "true" : "false");
        free(enc);
        free(dec);
    }
    printf("raw=%zu enc=%zu\n", raw_tot, enc_tot);
    free(line);
    fclose(f);
    return 0;
}
