#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef struct { const char *key; int val; } Slot;
typedef struct { Slot *s; size_t cap, len; } Map;

static uint64_t hash(const char *k) {
    uint64_t h = 14695981039346656037ULL;
    while (*k) h = (h ^ (unsigned char)*k++) * 1099511628211ULL;
    return h;
}

static Slot *find(Map *m, const char *k) {
    size_t mask = m->cap - 1, i = hash(k) & mask;
    while (m->s[i].key && strcmp(m->s[i].key, k) != 0) i = (i + 1) & mask;
    return &m->s[i];
}

static int grow(Map *m) {
    Slot *old = m->s;
    size_t n = m->cap;
    m->cap = n * 2;
    m->s = calloc(m->cap, sizeof(Slot));
    if (!m->s) { m->s = old; m->cap = n; return -1; }
    for (size_t i = 0; i < n; i++)
        if (old[i].key) *find(m, old[i].key) = old[i];
    free(old);
    return 0;
}

static int add(Map *m, const char *k, int d) {
    if (m->len * 2 >= m->cap && grow(m) < 0) return -1;
    Slot *s = find(m, k);
    if (!s->key) { s->key = k; m->len++; }
    s->val += d;
    return 0;
}

int main(void) {
    const char *words[] = {"the", "cat", "sat", "on", "the", "mat", "the", "end"};
    Map m = {calloc(8, sizeof(Slot)), 8, 0};
    if (!m.s) return 1;
    for (size_t i = 0; i < sizeof words / sizeof *words; i++)
        if (add(&m, words[i], 1) < 0) return 1;
    printf("distinct=%zu the=%d\n", m.len, find(&m, "the")->val);
    free(m.s);
    return 0;
}
