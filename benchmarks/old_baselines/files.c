#include <stdio.h>
#include <stdlib.h>

int main(int argc, char **argv) {
    if (argc < 3) {
        fprintf(stderr, "usage: %s in out\n", argv[0]);
        return 2;
    }
    FILE *in = fopen(argv[1], "rb");
    if (!in) { perror(argv[1]); return 1; }
    FILE *out = fopen(argv[2], "wb");
    if (!out) { perror(argv[2]); fclose(in); return 1; }
    char *line = NULL;
    size_t cap = 0;
    ssize_t k;
    int n = 0;
    long bytes = 0;
    while ((k = getline(&line, &cap, in)) > 0) {
        n++;
        bytes += k;
        fprintf(out, "%d: %s", n, line);
    }
    free(line);
    fclose(in);
    if (fclose(out) != 0) { perror(argv[2]); return 1; }
    printf("%d lines, %ld bytes\n", n, bytes);
    return 0;
}
