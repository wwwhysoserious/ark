#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define MAXF 16

/* Splits one CSV line in place. Handles "quoted, fields" and "" escapes. */
static int split_row(char *p, char **f, int max) {
    int n = 0;
    while (n < max) {
        char *out = p;
        if (*p == '"') {
            out = ++p;
            f[n++] = out;
            while (*p) {
                if (*p == '"') {
                    if (p[1] != '"') { p++; break; }
                    p++;
                }
                *out++ = *p++;
            }
        } else {
            f[n++] = p;
            while (*p && *p != ',') p++;
            out = p;
        }
        int more = *p == ',';
        *out = '\0';
        if (!more) break;
        p++;
    }
    return n;
}

int main(int argc, char **argv) {
    const char *path = argc > 1 ? argv[1] : "data.csv";
    FILE *fp = fopen(path, "r");
    if (!fp) { perror(path); return 1; }
    char line[1024];
    char *f[MAXF];
    int rows = 0;
    double sum = 0;
    while (fgets(line, sizeof line, fp)) {
        line[strcspn(line, "\r\n")] = '\0';
        int n = split_row(line, f, MAXF);
        if (n < 2) continue;
        rows++;
        sum += atof(f[1]);
    }
    fclose(fp);
    printf("rows=%d sum=%.2f\n", rows, sum);
    return 0;
}
