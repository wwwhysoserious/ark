#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>

typedef struct {
    int to;
    int64_t w;
} Edge;

typedef struct {
    Edge *data;
    size_t len, cap;
} EdgeVec;

static void push_edge(EdgeVec *v, Edge e) {
    if (v->len == v->cap) {
        v->cap = v->cap ? v->cap * 2 : 8;
        v->data = realloc(v->data, v->cap * sizeof(Edge));
    }
    v->data[v->len++] = e;
}

int main(int argc, char **argv) {
    if (argc < 2) {
        fprintf(stderr, "usage: dijkstra <file>\n");
        return 1;
    }
    FILE *f = fopen(argv[1], "r");
    if (!f) return 1;
    int n = 0, src = 0;
    if (fscanf(f, "%d %d", &n, &src) != 2 || n <= 0) { fclose(f); return 1; }
    EdgeVec *adj = calloc((size_t)n, sizeof(EdgeVec));
    int u, v;
    long long w;
    while (fscanf(f, "%d %d %lld", &u, &v, &w) == 3) {
        push_edge(&adj[u], (Edge){v, (int64_t)w});
    }
    fclose(f);

    const int64_t INF = 1000000000000LL;
    int64_t *dist = malloc((size_t)n * sizeof(int64_t));
    int *prev = malloc((size_t)n * sizeof(int));
    unsigned char *vis = calloc((size_t)n, 1);
    for (int i = 0; i < n; i++) { dist[i] = INF; prev[i] = -1; }
    dist[src] = 0;

    for (int it = 0; it < n; it++) {
        int cur = -1;
        int64_t best = INF;
        for (int i = 0; i < n; i++) {
            if (!vis[i] && dist[i] < best) { best = dist[i]; cur = i; }
        }
        if (cur == -1) break;
        vis[cur] = 1;
        for (size_t i = 0; i < adj[cur].len; i++) {
            Edge e = adj[cur].data[i];
            int64_t nd = dist[cur] + e.w;
            if (nd < dist[e.to]) { dist[e.to] = nd; prev[e.to] = cur; }
        }
    }

    int *rev = malloc((size_t)n * sizeof(int));
    for (int i = 0; i < n; i++) {
        if (dist[i] >= INF) {
            printf("%d: INF\n", i);
            continue;
        }
        int rl = 0;
        for (int c = i; c != -1; c = prev[c]) rev[rl++] = c;
        printf("%d: dist=%lld path=", i, (long long)dist[i]);
        for (int j = rl - 1; j >= 0; j--) printf("%s%d", j < rl - 1 ? "->" : "", rev[j]);
        printf("\n");
    }
    free(rev);
    free(dist);
    free(prev);
    free(vis);
    for (int i = 0; i < n; i++) free(adj[i].data);
    free(adj);
    return 0;
}
