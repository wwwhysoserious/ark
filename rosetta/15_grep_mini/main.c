#include <ctype.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static char *to_lower_dup(const char *s) {
    size_t n = strlen(s);
    char *out = malloc(n + 1);
    for (size_t i = 0; i < n; i++) out[i] = (char)tolower((unsigned char)s[i]);
    out[n] = '\0';
    return out;
}

int main(int argc, char **argv) {
    if (argc < 3) {
        fprintf(stderr, "usage: grep <file> <pattern>\n");
        return 1;
    }
    FILE *f = fopen(argv[1], "r");
    if (!f) return 1;
    char *pat = to_lower_dup(argv[2]);
    char *line = NULL;
    size_t cap = 0;
    ssize_t len;
    int lineno = 0, matches = 0;
    while ((len = getline(&line, &cap, f)) != -1) {
        lineno++;
        while (len > 0 && (line[len - 1] == '\n' || line[len - 1] == '\r')) line[--len] = '\0';
        char *low = to_lower_dup(line);
        if (strstr(low, pat) != NULL) {
            printf("%d:%s\n", lineno, line);
            matches++;
        }
        free(low);
    }
    printf("matches=%d\n", matches);
    free(pat);
    free(line);
    fclose(f);
    return 0;
}
