#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>

int main(int argc, char *argv[]) {
    if (argc < 2) {
        return 1;
    }

    FILE *fp = fopen(argv[1], "r");
    if (!fp) {
        return 1;
    }

    int n = 0;
    if (fscanf(fp, "%d", &n) != 1 || n < 1 || n > 64) {
        fclose(fp);
        return 1;
    }

    int64_t m[64][64];
    for (int i = 0; i < n; i++) {
        for (int j = 0; j < n; j++) {
            if (fscanf(fp, "%" SCNd64, &m[i][j]) != 1) {
                fclose(fp);
                return 1;
            }
        }
    }
    fclose(fp);

    int64_t p[64][64];
    int64_t trace = 0;

    for (int i = 0; i < n; i++) {
        for (int j = 0; j < n; j++) {
            int64_t sum = 0;
            for (int k = 0; k < n; k++) {
                sum += m[i][k] * m[k][j];
            }
            p[i][j] = sum;
            if (i == j) {
                trace += sum;
            }
        }
    }

    for (int i = 0; i < n; i++) {
        for (int j = 0; j < n; j++) {
            if (j > 0) {
                putchar(' ');
            }
            printf("%" PRId64, p[i][j]);
        }
        putchar('\n');
    }
    printf("trace=%" PRId64 "\n", trace);

    return 0;
}
