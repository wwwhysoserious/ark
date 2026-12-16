#include <stdio.h>
#include <stdlib.h>

static void swap(int *a, int *b) {
    int t = *a;
    *a = *b;
    *b = t;
}

static void quicksort(int *a, size_t n) {
    if (n < 2) return;
    swap(&a[n / 2], &a[n - 1]);
    int p = a[n - 1];
    size_t s = 0;
    for (size_t i = 0; i + 1 < n; i++)
        if (a[i] < p) swap(&a[i], &a[s++]);
    swap(&a[s], &a[n - 1]);
    quicksort(a, s);
    quicksort(a + s + 1, n - s - 1);
}

int main(void) {
    size_t n = 100000;
    int *a = malloc(n * sizeof *a);
    if (!a) return 1;
    unsigned x = 12345;
    for (size_t i = 0; i < n; i++) {
        x = x * 1103515245u + 12345u;
        a[i] = (int)(x >> 8);
    }
    quicksort(a, n);
    for (size_t i = 1; i < n; i++) {
        if (a[i - 1] > a[i]) {
            puts("not sorted");
            free(a);
            return 1;
        }
    }
    printf("sorted %d %d\n", a[0], a[n - 1]);
    free(a);
    return 0;
}
