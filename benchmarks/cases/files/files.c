#include <stdio.h>
#include <stdlib.h>

int main(int argc, char **argv) {
    if (argc < 3) return fputs("usage: in out\n", stderr), 2;
    FILE *in = fopen(argv[1], "rb"), *out = fopen(argv[2], "wb");
    if (!in || !out) return perror("open"), 1;
    char *line = NULL;
    size_t cap = 0;
    ssize_t k;
    int n = 0;
    long bytes = 0;
    while ((k = getline(&line, &cap, in)) > 0) {
        bytes += k;
        fprintf(out, "%d: %s", ++n, line);
    }
    if (fclose(out)) return perror("close"), 1;
    printf("%d lines, %ld bytes\n", n, bytes);
    return 0;
}
