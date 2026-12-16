#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef struct {
    char *word;
    size_t len;
    size_t count;
    uint64_t hash;
} Entry;

typedef struct {
    Entry *buckets;
    size_t cap;
    size_t size;
} HashTable;

static inline int is_ascii_alnum(unsigned char c) {
    return (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') || (c >= '0' && c <= '9');
}

static inline char to_ascii_lower(unsigned char c) {
    return (c >= 'A' && c <= 'Z') ? (char)(c + ('a' - 'A')) : (char)c;
}

static uint64_t fnv1a_hash(const char *s, size_t len) {
    uint64_t h = 14695981039346656037ULL;
    for (size_t i = 0; i < len; i++) {
        h ^= (unsigned char)s[i];
        h *= 1099511628211ULL;
    }
    return h;
}

static void ht_init(HashTable *ht, size_t initial_cap) {
    ht->cap = initial_cap;
    ht->size = 0;
    ht->buckets = (Entry *)calloc(ht->cap, sizeof(Entry));
    if (!ht->buckets) {
        fprintf(stderr, "Out of memory\n");
        exit(1);
    }
}

static void ht_resize(HashTable *ht, size_t new_cap) {
    Entry *new_buckets = (Entry *)calloc(new_cap, sizeof(Entry));
    if (!new_buckets) {
        fprintf(stderr, "Out of memory\n");
        exit(1);
    }
    size_t mask = new_cap - 1;
    for (size_t i = 0; i < ht->cap; i++) {
        if (ht->buckets[i].word != NULL) {
            size_t idx = (size_t)(ht->buckets[i].hash & mask);
            while (new_buckets[idx].word != NULL) {
                idx = (idx + 1) & mask;
            }
            new_buckets[idx] = ht->buckets[i];
        }
    }
    free(ht->buckets);
    ht->buckets = new_buckets;
    ht->cap = new_cap;
}

static void ht_insert(HashTable *ht, const char *word, size_t len) {
    if ((ht->size + 1) * 2 > ht->cap) {
        ht_resize(ht, ht->cap * 2);
    }
    uint64_t h = fnv1a_hash(word, len);
    size_t mask = ht->cap - 1;
    size_t idx = (size_t)(h & mask);
    while (ht->buckets[idx].word != NULL) {
        if (ht->buckets[idx].hash == h &&
            ht->buckets[idx].len == len &&
            memcmp(ht->buckets[idx].word, word, len) == 0) {
            ht->buckets[idx].count++;
            return;
        }
        idx = (idx + 1) & mask;
    }
    char *copy = (char *)malloc(len + 1);
    if (!copy) {
        fprintf(stderr, "Out of memory\n");
        exit(1);
    }
    memcpy(copy, word, len);
    copy[len] = '\0';
    ht->buckets[idx].word = copy;
    ht->buckets[idx].len = len;
    ht->buckets[idx].count = 1;
    ht->buckets[idx].hash = h;
    ht->size++;
}

static int cmp_entries(const void *pa, const void *pb) {
    const Entry *a = *(const Entry *const *)pa;
    const Entry *b = *(const Entry *const *)pb;
    if (a->count > b->count) return -1;
    if (a->count < b->count) return 1;
    return strcmp(a->word, b->word);
}

int main(int argc, char **argv) {
    if (argc < 2) {
        fprintf(stderr, "Usage: %s <file>\n", argc > 0 ? argv[0] : "wordfreq");
        return 1;
    }

    FILE *fp = fopen(argv[1], "rb");
    if (!fp) {
        perror("fopen");
        return 1;
    }

    HashTable ht;
    ht_init(&ht, 1024);

    size_t word_cap = 256;
    size_t word_len = 0;
    char *word_buf = (char *)malloc(word_cap);
    if (!word_buf) {
        fprintf(stderr, "Out of memory\n");
        fclose(fp);
        return 1;
    }

    unsigned char read_buf[65536];
    size_t n;
    while ((n = fread(read_buf, 1, sizeof(read_buf), fp)) > 0) {
        for (size_t i = 0; i < n; i++) {
            unsigned char c = read_buf[i];
            if (is_ascii_alnum(c)) {
                if (word_len == word_cap) {
                    word_cap *= 2;
                    char *tmp = (char *)realloc(word_buf, word_cap);
                    if (!tmp) {
                        fprintf(stderr, "Out of memory\n");
                        free(word_buf);
                        fclose(fp);
                        return 1;
                    }
                    word_buf = tmp;
                }
                word_buf[word_len++] = to_ascii_lower(c);
            } else if (word_len > 0) {
                ht_insert(&ht, word_buf, word_len);
                word_len = 0;
            }
        }
    }
    if (word_len > 0) {
        ht_insert(&ht, word_buf, word_len);
    }

    free(word_buf);
    fclose(fp);

    if (ht.size > 0) {
        Entry **items = (Entry **)malloc(ht.size * sizeof(Entry *));
        if (!items) {
            fprintf(stderr, "Out of memory\n");
            return 1;
        }
        size_t j = 0;
        for (size_t i = 0; i < ht.cap; i++) {
            if (ht.buckets[i].word != NULL) {
                items[j++] = &ht.buckets[i];
            }
        }
        qsort(items, ht.size, sizeof(Entry *), cmp_entries);
        size_t limit = ht.size < 5 ? ht.size : 5;
        for (size_t i = 0; i < limit; i++) {
            printf("%s %zu\n", items[i]->word, items[i]->count);
        }
        free(items);
    }

    for (size_t i = 0; i < ht.cap; i++) {
        free(ht.buckets[i].word);
    }
    free(ht.buckets);

    return 0;
}
