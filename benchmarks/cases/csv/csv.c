#include <stdio.h>
#include <stdlib.h>
#include <string.h>

/* Splits one CSV line in place. Handles "quoted, fields" and "" escapes. */
static int split(char *s, char **f) {
    int n = 0;
    for (;;) {
        char *o = s;
        f[n++] = s;
        if (*s == '"') {
            f[n - 1] = o = ++s;
            for (; *s; *o++ = *s++)
                if (*s == '"' && *++s != '"') break;
        } else {
            while (*s && *s != ',') s++;
            o = s;
        }
        int e = *s == ',';
        *o = 0;
        if (!e) return n;
        s++;
    }
}

int main(int argc, char **argv) {
    const char *path = argc > 1 ? argv[1] : "data.csv";
    FILE *fp = fopen(path, "r");
    if (!fp) return perror(path), 1;
    char line[1024], *f[1024];
    int rows = 0;
    double sum = 0;
    while (fgets(line, sizeof line, fp)) {
        line[strcspn(line, "\r\n")] = 0;
        if (split(line, f) < 2) continue;
        rows++;
        sum += atof(f[1]);
    }
    printf("rows=%d sum=%.2f\n", rows, sum);
    return 0;
}
