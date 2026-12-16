#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef struct {
    uint64_t hash;
    uint64_t count;
    size_t offset;
    size_t len;
} Entry;

typedef struct {
    Entry *entries;
    size_t capacity;
    size_t size;
    char *arena;
    size_t arena_len;
    size_t arena_cap;
} WordTable;

static void *xmalloc(size_t size) {
    void *p = malloc(size);
    if (!p) {
        fprintf(stderr, "Out of memory\n");
        exit(EXIT_FAILURE);
    }
    return p;
}

static void *xcalloc(size_t count, size_t size) {
    void *p = calloc(count, size);
    if (!p) {
        fprintf(stderr, "Out of memory\n");
        exit(EXIT_FAILURE);
    }
    return p;
}

static void *xrealloc(void *ptr, size_t size) {
    void *p = realloc(ptr, size);
    if (!p) {
        fprintf(stderr, "Out of memory\n");
        exit(EXIT_FAILURE);
    }
    return p;
}

static uint64_t fnv1a_hash(const char *data, size_t len) {
    uint64_t h = UINT64_C(14695981039346656037);
    for (size_t i = 0; i < len; i++) {
        h ^= (unsigned char)data[i];
        h *= UINT64_C(1099511628211);
    }
    return h;
}

static void table_init(WordTable *t) {
    t->capacity = 1024;
    t->size = 0;
    t->entries = xcalloc(t->capacity, sizeof(Entry));
    t->arena_cap = 16384;
    t->arena_len = 0;
    t->arena = xmalloc(t->arena_cap);
}

static void table_free(WordTable *t) {
    free(t->entries);
    free(t->arena);
}

static void table_rehash(WordTable *t, size_t new_cap) {
    Entry *new_entries = xcalloc(new_cap, sizeof(Entry));
    size_t mask = new_cap - 1;
    for (size_t i = 0; i < t->capacity; i++) {
        if (t->entries[i].count != 0) {
            size_t idx = (size_t)(t->entries[i].hash & mask);
            while (new_entries[idx].count != 0) {
                idx = (idx + 1) & mask;
            }
            new_entries[idx] = t->entries[i];
        }
    }
    free(t->entries);
    t->entries = new_entries;
    t->capacity = new_cap;
}

static void table_add(WordTable *t, const char *word, size_t len) {
    if ((t->size + 1) * 2 > t->capacity) {
        if (t->capacity > SIZE_MAX / 2) {
            fprintf(stderr, "Hash table capacity overflow\n");
            exit(EXIT_FAILURE);
        }
        table_rehash(t, t->capacity * 2);
    }

    uint64_t h = fnv1a_hash(word, len);
    size_t mask = t->capacity - 1;
    size_t idx = (size_t)(h & mask);
    while (t->entries[idx].count != 0) {
        Entry *e = &t->entries[idx];
        if (e->hash == h && e->len == len &&
            memcmp(t->arena + e->offset, word, len) == 0) {
            e->count++;
            return;
        }
        idx = (idx + 1) & mask;
    }

    if (len >= SIZE_MAX - t->arena_len) {
        fprintf(stderr, "Arena size overflow\n");
        exit(EXIT_FAILURE);
    }
    size_t needed = t->arena_len + len + 1;
    if (needed > t->arena_cap) {
        size_t new_cap = t->arena_cap;
        while (new_cap < needed) {
            if (new_cap > SIZE_MAX / 2) {
                new_cap = needed;
                break;
            }
            new_cap *= 2;
        }
        t->arena = xrealloc(t->arena, new_cap);
        t->arena_cap = new_cap;
    }

    size_t offset = t->arena_len;
    memcpy(t->arena + offset, word, len);
    t->arena[offset + len] = '\0';
    t->arena_len = needed;

    t->entries[idx].hash = h;
    t->entries[idx].count = 1;
    t->entries[idx].offset = offset;
    t->entries[idx].len = len;
    t->size++;
}

static void init_ascii_norm(unsigned char table[256]) {
    memset(table, 0, 256);
    for (int c = '0'; c <= '9'; c++) {
        table[c] = (unsigned char)c;
    }
    for (int c = 'a'; c <= 'z'; c++) {
        table[c] = (unsigned char)c;
    }
    for (int c = 'A'; c <= 'Z'; c++) {
        table[c] = (unsigned char)(c - 'A' + 'a');
    }
}

static int entry_is_better(const WordTable *t, const Entry *a, const Entry *b) {
    if (a->count != b->count) {
        return a->count > b->count;
    }
    return strcmp(t->arena + a->offset, t->arena + b->offset) < 0;
}

int main(int argc, char **argv) {
    if (argc < 2) {
        fprintf(stderr, "Usage: %s <file>\n", argc > 0 ? argv[0] : "wordfreq");
        return EXIT_FAILURE;
    }

    FILE *fp = fopen(argv[1], "rb");
    if (!fp) {
        perror(argv[1]);
        return EXIT_FAILURE;
    }

    unsigned char norm[256];
    init_ascii_norm(norm);

    WordTable table;
    table_init(&table);

    size_t word_cap = 256;
    size_t word_len = 0;
    char *word_buf = xmalloc(word_cap);

    unsigned char read_buf[65536];
    size_t nread;
    while ((nread = fread(read_buf, 1, sizeof(read_buf), fp)) > 0) {
        for (size_t i = 0; i < nread; i++) {
            unsigned char ch = norm[read_buf[i]];
            if (ch != 0) {
                if (word_len == word_cap) {
                    if (word_cap > SIZE_MAX / 2) {
                        fprintf(stderr, "Word length overflow\n");
                        free(word_buf);
                        table_free(&table);
                        fclose(fp);
                        return EXIT_FAILURE;
                    }
                    word_cap *= 2;
                    word_buf = xrealloc(word_buf, word_cap);
                }
                word_buf[word_len++] = (char)ch;
            } else if (word_len > 0) {
                table_add(&table, word_buf, word_len);
                word_len = 0;
            }
        }
    }

    if (ferror(fp)) {
        perror("fread");
        free(word_buf);
        table_free(&table);
        fclose(fp);
        return EXIT_FAILURE;
    }

    if (word_len > 0) {
        table_add(&table, word_buf, word_len);
    }

    Entry top[5];
    size_t top_n = 0;
    for (size_t i = 0; i < table.capacity; i++) {
        if (table.entries[i].count == 0) {
            continue;
        }
        Entry e = table.entries[i];
        if (top_n < 5) {
            size_t pos = top_n++;
            top[pos] = e;
            while (pos > 0 && entry_is_better(&table, &top[pos], &top[pos - 1])) {
                Entry tmp = top[pos - 1];
                top[pos - 1] = top[pos];
                top[pos] = tmp;
                pos--;
            }
        } else if (entry_is_better(&table, &e, &top[4])) {
            size_t pos = 4;
            top[pos] = e;
            while (pos > 0 && entry_is_better(&table, &top[pos], &top[pos - 1])) {
                Entry tmp = top[pos - 1];
                top[pos - 1] = top[pos];
                top[pos] = tmp;
                pos--;
            }
        }
    }

    for (size_t i = 0; i < top_n; i++) {
        printf("%s %" PRIu64 "\n", table.arena + top[i].offset, top[i].count);
    }

    free(word_buf);
    table_free(&table);
    fclose(fp);
    return EXIT_SUCCESS;
}
