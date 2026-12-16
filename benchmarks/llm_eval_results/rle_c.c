#include <ctype.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static char *read_line_file(const char *path, size_t *out_len) {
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
        if (len + 1 >= cap) {
            if (cap > SIZE_MAX / 2) {
                free(buf);
                fclose(fp);
                return NULL;
            }
            size_t new_cap = cap * 2;
            char *tmp = realloc(buf, new_cap);
            if (!tmp) {
                free(buf);
                fclose(fp);
                return NULL;
            }
            buf = tmp;
            cap = new_cap;
        }
        buf[len++] = (char)c;
    }

    if (ferror(fp)) {
        free(buf);
        fclose(fp);
        return NULL;
    }
    fclose(fp);

    while (len > 0 && (buf[len - 1] == '\n' || buf[len - 1] == '\r')) {
        len--;
    }
    buf[len] = '\0';
    *out_len = len;
    return buf;
}

static char *rle_encode(const char *input, size_t len, size_t *out_len) {
    if (len > (SIZE_MAX - 1) / 2) {
        return NULL;
    }
    char *encoded = malloc(len * 2 + 1);
    if (!encoded) {
        return NULL;
    }

    size_t enc_len = 0;
    for (size_t i = 0; i < len;) {
        char ch = input[i];
        size_t run = 1;
        while (i + run < len && input[i + run] == ch) {
            run++;
        }
        int written = sprintf(encoded + enc_len, "%zu%c", run, ch);
        if (written < 0) {
            free(encoded);
            return NULL;
        }
        enc_len += (size_t)written;
        i += run;
    }

    encoded[enc_len] = '\0';
    *out_len = enc_len;
    return encoded;
}

static char *rle_decode(const char *encoded, size_t enc_len, size_t initial_cap, size_t *out_len, int *out_valid) {
    size_t cap = initial_cap > 0 ? initial_cap + 1 : 1;
    size_t len = 0;
    char *decoded = malloc(cap);
    if (!decoded) {
        return NULL;
    }

    int valid = 1;
    size_t i = 0;
    while (i < enc_len) {
        if (!isdigit((unsigned char)encoded[i])) {
            valid = 0;
            break;
        }
        size_t count = 0;
        while (i < enc_len && isdigit((unsigned char)encoded[i])) {
            size_t digit = (size_t)(encoded[i] - '0');
            if (count > (SIZE_MAX - digit) / 10) {
                valid = 0;
                break;
            }
            count = count * 10 + digit;
            i++;
        }
        if (!valid || i >= enc_len || count == 0) {
            valid = 0;
            break;
        }

        char ch = encoded[i++];
        if (count > SIZE_MAX - 1 - len) {
            free(decoded);
            return NULL;
        }
        if (len + count >= cap) {
            size_t needed = len + count + 1;
            size_t new_cap = cap;
            while (new_cap < needed) {
                if (new_cap > SIZE_MAX / 2) {
                    new_cap = needed;
                    break;
                }
                new_cap *= 2;
            }
            char *tmp = realloc(decoded, new_cap);
            if (!tmp) {
                free(decoded);
                return NULL;
            }
            decoded = tmp;
            cap = new_cap;
        }
        memset(decoded + len, (unsigned char)ch, count);
        len += count;
    }

    decoded[len] = '\0';
    *out_len = len;
    *out_valid = valid;
    return decoded;
}

int main(int argc, char **argv) {
    if (argc < 2) {
        fprintf(stderr, "Usage: %s <input_file>\n", argc > 0 ? argv[0] : "rle");
        return 1;
    }

    size_t orig_len = 0;
    char *orig = read_line_file(argv[1], &orig_len);
    if (!orig) {
        fprintf(stderr, "Error reading input file: %s\n", argv[1]);
        return 1;
    }

    size_t enc_len = 0;
    char *encoded = rle_encode(orig, orig_len, &enc_len);
    if (!encoded) {
        free(orig);
        fprintf(stderr, "Error encoding input\n");
        return 1;
    }

    size_t dec_len = 0;
    int dec_valid = 0;
    char *decoded = rle_decode(encoded, enc_len, orig_len, &dec_len, &dec_valid);
    if (!decoded) {
        free(encoded);
        free(orig);
        fprintf(stderr, "Error decoding string\n");
        return 1;
    }

    int ok = dec_valid && dec_len == orig_len && (orig_len == 0 || memcmp(decoded, orig, orig_len) == 0);
    printf("%s %zu %s\n", encoded, enc_len, ok ? "OK" : "FAIL");

    free(decoded);
    free(encoded);
    free(orig);
    return 0;
}
