#include <ctype.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static char *clean_line(const char *s) {
    size_t n = strlen(s);
    char *out = malloc(n + 1);
    size_t j = 0;
    int in_sp = 1;
    for (size_t i = 0; i < n; i++) {
        unsigned char c = (unsigned char)s[i];
        if (isspace(c)) {
            if (!in_sp) { out[j++] = ' '; in_sp = 1; }
        } else {
            out[j++] = (char)tolower(c);
            in_sp = 0;
        }
    }
    if (j > 0 && out[j - 1] == ' ') j--;
    out[j] = '\0';
    return out;
}

int main(int argc, char **argv) {
    if (argc < 2) {
        fprintf(stderr, "usage: pipeline <file>\n");
        return 1;
    }
    FILE *f = fopen(argv[1], "r");
    if (!f) return 1;
    printf("== REPORT ==\n");
    char *line = NULL;
    size_t cap = 0;
    int idx = 0, cleaned = 0;
    while (getline(&line, &cap, f) != -1) {
        char *t = clean_line(line);
        cleaned++;
        if (t[0] != '\0') {
            idx++;
            printf("%d. %s\n", idx, t);
        }
        free(t);
    }
    free(line);
    fclose(f);
    printf("-- total: %d --\n", idx);
    printf("scopes_closed=%d\n", cleaned);
    return 0;
}
