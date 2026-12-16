#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static const char ALPH[] = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";

static char *b64_enc(const unsigned char *s, size_t n) {
    size_t olen = ((n + 2) / 3) * 4;
    char *out = malloc(olen + 1);
    size_t j = 0;
    for (size_t i = 0; i < n; i += 3) {
        uint32_t a = s[i];
        uint32_t b = (i + 1 < n) ? s[i + 1] : 0;
        uint32_t c = (i + 2 < n) ? s[i + 2] : 0;
        uint32_t v = (a << 16) | (b << 8) | c;
        out[j++] = ALPH[(v >> 18) & 63];
        out[j++] = ALPH[(v >> 12) & 63];
        out[j++] = (i + 1 < n) ? ALPH[(v >> 6) & 63] : '=';
        out[j++] = (i + 2 < n) ? ALPH[v & 63] : '=';
    }
    out[j] = '\0';
    return out;
}

static int b64_val(unsigned char c) {
    if (c >= 'A' && c <= 'Z') return c - 'A';
    if (c >= 'a' && c <= 'z') return c - 'a' + 26;
    if (c >= '0' && c <= '9') return c - '0' + 52;
    if (c == '+') return 62;
    if (c == '/') return 63;
    return -1;
}

static char *b64_dec(const char *s, size_t *out_len) {
    size_t n = strlen(s);
    if (n % 4 != 0) return NULL;
    char *out = malloc((n / 4) * 3 + 1);
    size_t j = 0;
    for (size_t i = 0; i < n; i += 4) {
        int v0 = b64_val((unsigned char)s[i]);
        int v1 = b64_val((unsigned char)s[i + 1]);
        if (v0 < 0 || v1 < 0) { free(out); return NULL; }
        int p2 = (s[i + 2] == '=');
        int p3 = (s[i + 3] == '=');
        int v2 = p2 ? 0 : b64_val((unsigned char)s[i + 2]);
        int v3 = p3 ? 0 : b64_val((unsigned char)s[i + 3]);
        if (v2 < 0 || v3 < 0) { free(out); return NULL; }
        uint32_t v = ((uint32_t)v0 << 18) | ((uint32_t)v1 << 12) | ((uint32_t)v2 << 6) | (uint32_t)v3;
        out[j++] = (char)((v >> 16) & 255);
        if (!p2) out[j++] = (char)((v >> 8) & 255);
        if (!p3) out[j++] = (char)(v & 255);
    }
    out[j] = '\0';
    *out_len = j;
    return out;
}

int main(int argc, char **argv) {
    if (argc < 2) {
        fprintf(stderr, "usage: base64 <file>\n");
        return 1;
    }
    FILE *f = fopen(argv[1], "r");
    if (!f) return 1;
    char *line = NULL;
    size_t cap = 0;
    ssize_t len;
    int all_ok = 1, cnt = 0;
    while ((len = getline(&line, &cap, f)) != -1) {
        while (len > 0 && (line[len - 1] == '\n' || line[len - 1] == '\r')) line[--len] = '\0';
        char *enc = b64_enc((const unsigned char *)line, (size_t)len);
        size_t dlen = 0;
        char *dec = b64_dec(enc, &dlen);
        if (!dec) { free(enc); free(line); fclose(f); return 1; }
        int ok = (dlen == (size_t)len && memcmp(dec, line, dlen) == 0);
        if (!ok) all_ok = 0;
        cnt++;
        printf("%s ok=%s\n", enc, ok ? "true" : "false");
        free(enc);
        free(dec);
    }
    printf("lines=%d all_ok=%s\n", cnt, all_ok ? "true" : "false");
    free(line);
    fclose(f);
    return 0;
}
