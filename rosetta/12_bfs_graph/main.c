#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef struct {
    int *data;
    size_t len, cap;
} IntVec;

static void vec_push(IntVec *v, int x) {
    if (v->len == v->cap) {
        v->cap = v->cap ? v->cap * 2 : 8;
        v->data = realloc(v->data, v->cap * sizeof(int));
    }
    v->data[v->len++] = x;
}

static void bfs(IntVec *adj, int n, int src, int dst) {
    int *dist = malloc((size_t)n * sizeof(int));
    int *prev = malloc((size_t)n * sizeof(int));
    int *q = malloc((size_t)n * sizeof(int));
    for (int i = 0; i < n; i++) { dist[i] = -1; prev[i] = -1; }
    int h = 0, t = 0;
    dist[src] = 0;
    q[t++] = src;
    while (h < t) {
        int u = q[h++];
        if (u == dst) break;
        for (size_t i = 0; i < adj[u].len; i++) {
            int v = adj[u].data[i];
            if (dist[v] == -1) {
                dist[v] = dist[u] + 1;
                prev[v] = u;
                q[t++] = v;
            }
        }
    }
    if (dist[dst] == -1) {
        printf("%d->%d: unreachable\n", src, dst);
    } else {
        int *rev = malloc((size_t)n * sizeof(int));
        int rl = 0;
        for (int cur = dst; cur != -1; cur = prev[cur]) rev[rl++] = cur;
        printf("%d->%d: dist=%d path=", src, dst, dist[dst]);
        for (int i = rl - 1; i >= 0; i--) {
            printf("%s%d", i < rl - 1 ? "->" : "", rev[i]);
        }
        printf("\n");
        free(rev);
    }
    free(dist);
    free(prev);
    free(q);
}

int main(int argc, char **argv) {
    if (argc < 2) {
        fprintf(stderr, "usage: bfs <file>\n");
        return 1;
    }
    FILE *f = fopen(argv[1], "r");
    if (!f) return 1;
    int n = 0;
    if (fscanf(f, "%d", &n) != 1 || n <= 0) { fclose(f); return 1; }
    IntVec *adj = calloc((size_t)n, sizeof(IntVec));
    char kind[8];
    int a, b;
    while (fscanf(f, "%7s %d %d", kind, &a, &b) == 3) {
        if (kind[0] == 'E') vec_push(&adj[a], b);
        else if (kind[0] == 'Q') bfs(adj, n, a, b);
    }
    fclose(f);
    for (int i = 0; i < n; i++) free(adj[i].data);
    free(adj);
    return 0;
}
