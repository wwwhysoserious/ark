//@str inc=<stdint.h>
typedef struct { uint8_t *p; int64_t n; int64_t cap; } ak_str;

//@trap inc=<stdio.h>,<stdlib.h>
static void ak_trap(const char *msg) {
    fputs(msg, stderr);
    fputc('\n', stderr);
    abort();
}

//@arena inc=<stdlib.h>,<stdint.h>,<string.h> deps=trap
typedef struct ak_chunk {
    struct ak_chunk *prev;
    size_t cap;
    size_t used;
    uint64_t data[];
} ak_chunk;

typedef struct {
    ak_chunk *head;
} ak_arena;

static ak_arena ak_def_arena = {0};
static ak_arena *ak_amb = &ak_def_arena;

static void *ak_alloc(ak_arena *a, size_t n) {
    if (!a) a = ak_amb;
    if (n == 0) n = 1;
    size_t sz = (n + 7u) & ~(size_t)7u;
    ak_chunk *c = a->head;
    if (!c || c->cap - c->used < sz) {
        size_t cap = sz > 65536u ? sz : 65536u;
        c = (ak_chunk *)malloc(sizeof(ak_chunk) + cap);
        if (!c) ak_trap("out of memory");
        c->prev = a->head;
        c->cap = cap;
        c->used = 0;
        a->head = c;
    }
    void *p = (uint8_t *)c->data + c->used;
    c->used += sz;
    memset(p, 0, n);
    return p;
}

//@arena_free deps=arena
static void ak_arena_free(ak_arena *a) {
    ak_chunk *c = a->head;
    while (c) {
        ak_chunk *prev = c->prev;
        free(c);
        c = prev;
    }
    a->head = NULL;
}
