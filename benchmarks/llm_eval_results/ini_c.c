#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/types.h>

static void *xmalloc(size_t n) {
    void *p = malloc(n ? n : 1);
    if (!p) {
        fprintf(stderr, "out of memory\n");
        exit(EXIT_FAILURE);
    }
    return p;
}

static void *xcalloc(size_t nmemb, size_t size) {
    void *p = calloc(nmemb ? nmemb : 1, size ? size : 1);
    if (!p) {
        fprintf(stderr, "out of memory\n");
        exit(EXIT_FAILURE);
    }
    return p;
}

static char *xstrdup(const char *s) {
    size_t n = strlen(s) + 1;
    char *p = xmalloc(n);
    memcpy(p, s, n);
    return p;
}

static int is_ascii_ws(unsigned char c) {
    return c == ' ' || c == '\t' || c == '\r' || c == '\n';
}

static char *trim_inplace(char *s, size_t *out_len) {
    size_t len = strlen(s);
    size_t start = 0;
    while (start < len && is_ascii_ws((unsigned char)s[start])) {
        start++;
    }
    while (len > start && is_ascii_ws((unsigned char)s[len - 1])) {
        len--;
    }
    s[len] = '\0';
    if (out_len) {
        *out_len = len - start;
    }
    return s + start;
}

typedef struct Entry {
    char *sec;
    char *key;
    char *val;
    uint64_t hash;
    struct Entry *next;
} Entry;

typedef struct {
    Entry **buckets;
    size_t cap;
    size_t count;
} HashMap;

static uint64_t hash_pair(const char *sec, const char *key) {
    uint64_t h = 14695981039346656037ULL;
    for (const unsigned char *p = (const unsigned char *)sec; *p; p++) {
        h ^= *p;
        h *= 1099511628211ULL;
    }
    h ^= 0x00;
    h *= 1099511628211ULL;
    for (const unsigned char *p = (const unsigned char *)key; *p; p++) {
        h ^= *p;
        h *= 1099511628211ULL;
    }
    return h;
}

static void map_init(HashMap *m) {
    m->cap = 64;
    m->count = 0;
    m->buckets = xcalloc(m->cap, sizeof(Entry *));
}

static void map_resize(HashMap *m, size_t new_cap) {
    Entry **new_buckets = xcalloc(new_cap, sizeof(Entry *));
    for (size_t i = 0; i < m->cap; i++) {
        Entry *e = m->buckets[i];
        while (e) {
            Entry *next = e->next;
            size_t idx = (size_t)(e->hash & (new_cap - 1));
            e->next = new_buckets[idx];
            new_buckets[idx] = e;
            e = next;
        }
    }
    free(m->buckets);
    m->buckets = new_buckets;
    m->cap = new_cap;
}

static void map_set(HashMap *m, const char *sec, const char *key, const char *val) {
    uint64_t h = hash_pair(sec, key);
    size_t idx = (size_t)(h & (m->cap - 1));
    for (Entry *e = m->buckets[idx]; e; e = e->next) {
        if (e->hash == h && strcmp(e->sec, sec) == 0 && strcmp(e->key, key) == 0) {
            free(e->val);
            e->val = xstrdup(val);
            return;
        }
    }
    if (m->count >= m->cap) {
        map_resize(m, m->cap * 2);
        idx = (size_t)(h & (m->cap - 1));
    }
    Entry *e = xmalloc(sizeof(Entry));
    e->sec = xstrdup(sec);
    e->key = xstrdup(key);
    e->val = xstrdup(val);
    e->hash = h;
    e->next = m->buckets[idx];
    m->buckets[idx] = e;
    m->count++;
}

static const char *map_get(const HashMap *m, const char *sec, const char *key) {
    uint64_t h = hash_pair(sec, key);
    size_t idx = (size_t)(h & (m->cap - 1));
    for (Entry *e = m->buckets[idx]; e; e = e->next) {
        if (e->hash == h && strcmp(e->sec, sec) == 0 && strcmp(e->key, key) == 0) {
            return e->val;
        }
    }
    return NULL;
}

static void map_free(HashMap *m) {
    for (size_t i = 0; i < m->cap; i++) {
        Entry *e = m->buckets[i];
        while (e) {
            Entry *next = e->next;
            free(e->sec);
            free(e->key);
            free(e->val);
            free(e);
            e = next;
        }
    }
    free(m->buckets);
    m->buckets = NULL;
    m->cap = 0;
    m->count = 0;
}

int main(int argc, char **argv) {
    if (argc < 3) {
        fprintf(stderr, "Usage: %s <ini_file> <queries_file>\n", argc > 0 ? argv[0] : "ini");
        return EXIT_FAILURE;
    }

    FILE *ini_fp = fopen(argv[1], "r");
    if (!ini_fp) {
        perror(argv[1]);
        return EXIT_FAILURE;
    }

    HashMap map;
    map_init(&map);
    char *current_section = xstrdup("");

    char *line = NULL;
    size_t line_cap = 0;
    ssize_t nread;

    while ((nread = getline(&line, &line_cap, ini_fp)) != -1) {
        size_t len = 0;
        char *s = trim_inplace(line, &len);
        if (len == 0 || s[0] == '#') {
            continue;
        }
        if (len >= 2 && s[0] == '[' && s[len - 1] == ']') {
            s[len - 1] = '\0';
            char *sec_name = trim_inplace(s + 1, NULL);
            free(current_section);
            current_section = xstrdup(sec_name);
            continue;
        }
        char *eq = strchr(s, '=');
        if (eq) {
            *eq = '\0';
            char *key = trim_inplace(s, NULL);
            char *val = trim_inplace(eq + 1, NULL);
            map_set(&map, current_section, key, val);
        }
    }
    fclose(ini_fp);

    FILE *q_fp = fopen(argv[2], "r");
    if (!q_fp) {
        perror(argv[2]);
        free(line);
        free(current_section);
        map_free(&map);
        return EXIT_FAILURE;
    }

    while ((nread = getline(&line, &line_cap, q_fp)) != -1) {
        size_t len = 0;
        char *q = trim_inplace(line, &len);
        if (len == 0) {
            continue;
        }
        char *dot = strchr(q, '.');
        const char *val = NULL;
        if (dot) {
            *dot = '\0';
            val = map_get(&map, q, dot + 1);
            *dot = '.';
        }
        printf("%s=%s\n", q, val ? val : "MISSING");
    }

    fclose(q_fp);
    free(line);
    free(current_section);
    map_free(&map);
    return 0;
}
