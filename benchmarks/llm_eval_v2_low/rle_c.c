#include <ctype.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static char *read_line_from_file(const char *path, size_t *out_len) {
    FILE *fp = fopen(path, "rb");
    if (!fp) {
        return NULL;
    }

    size_t cap = 256;
    size_t len = 0;
    char *buf = malloc(cap);
    if (!buf) {
        fclose(fp);
        return NULL;
    }

    int c;
    while ((c = fgetc(fp)) != EOF) {
        if (c == '\r' || c == '\n') {
            break;
        }
        if (len + 1 >= cap) {
            cap *= 2;
            char *tmp = realloc(buf, cap);
            if (!tmp) {
                free(buf);
                fclose(fp);
                return NULL;
            }
            buf = tmp;
        }
        buf[len++] = (char)c;
    }
    buf[len] = '\0';
    fclose(fp);

    if (out_len) {
        *out_len = len;
    }
    return buf;
}

static char *rle_encode(const char *input, size_t len, size_t *out_len) {
    size_t cap = len * 2 + 16;
    char *out = malloc(cap);
    if (!out) {
        return NULL;
    }

    size_t pos = 0;
    size_t i = 0;
    while (i < len) {
        char ch = input[i];
        size_t count = 1;
        while (i + count < len && input[i + count] == ch) {
            count++;
        }

        if (pos + 32 >= cap) {
            cap = (cap + 32) * 2;
            char *tmp = realloc(out, cap);
            if (!tmp) {
                free(out);
                return NULL;
            }
            out = tmp;
        }

        int written = snprintf(out + pos, cap - pos, "%zu%c", count, ch);
        if (written < 0) {
            free(out);
            return NULL;
        }
        pos += (size_t)written;
        i += count;
    }

    out[pos] = '\0';
    if (out_len) {
        *out_len = pos;
    }
    return out;
}

static char *rle_decode(const char *encoded, size_t enc_len) {
    size_t cap = enc_len + 16;
    char *out = malloc(cap);
    if (!out) {
        return NULL;
    }

    size_t pos = 0;
    size_t i = 0;
    while (i < enc_len) {
        size_t count = 0;
        while (i < enc_len && isdigit((unsigned char)encoded[i])) {
            count = count * 10 + (size_t)(encoded[i] - '0');
            i++;
        }
        if (i >= enc_len) {
            free(out);
            return NULL;
        }
        char ch = encoded[i++];

        if (pos + count + 1 > cap) {
            while (pos + count + 1 > cap) {
                cap *= 2;
            }
            char *tmp = realloc(out, cap);
            if (!tmp) {
                free(out);
                return NULL;
            }
            out = tmp;
        }

        memset(out + pos, ch, count);
        pos += count;
    }

    out[pos] = '\0';
    return out;
}

int main(int argc, char **argv) {
    if (argc < 2) {
        fprintf(stderr, "Usage: %s <input_file>\n", argv[0]);
        return 1;
    }

    size_t orig_len = 0;
    char *orig = read_line_from_file(argv[1], &orig_len);
    if (!orig) {
        fprintf(stderr, "Error reading file: %s\n", argv[1]);
        return 1;
    }

    size_t enc_len = 0;
    char *encoded = rle_encode(orig, orig_len, &enc_len);
    if (!encoded) {
        free(orig);
        return 1;
    }

    char *decoded = rle_decode(encoded, enc_len);
    const char *status = (decoded && strcmp(orig, decoded) == 0) ? "OK" : "FAIL";

    printf("%s %zu %s\n", encoded, enc_len, status);

    free(decoded);
    free(encoded);
    free(orig);
    return 0;
}
