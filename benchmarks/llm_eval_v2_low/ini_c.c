#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef struct {
    char *section;
    char *key;
    char *value;
} Entry;

typedef struct {
    Entry *items;
    size_t count;
    size_t capacity;
} EntryList;

static int is_ws(char c) {
    return c == ' ' || c == '\t' || c == '\r' || c == '\n';
}

static char *trim_inplace(char *s) {
    while (*s && is_ws(*s)) {
        s++;
    }
    size_t len = strlen(s);
    while (len > 0 && is_ws(s[len - 1])) {
        s[--len] = '\0';
    }
    return s;
}

static char *xstrdup(const char *s) {
    size_t len = strlen(s) + 1;
    char *p = malloc(len);
    if (!p) {
        perror("malloc");
        exit(EXIT_FAILURE);
    }
    memcpy(p, s, len);
    return p;
}

static void list_set(EntryList *list, const char *section, const char *key, const char *value) {
    for (size_t i = 0; i < list->count; i++) {
        if (strcmp(list->items[i].section, section) == 0 &&
            strcmp(list->items[i].key, key) == 0) {
            free(list->items[i].value);
            list->items[i].value = xstrdup(value);
            return;
        }
    }
    if (list->count == list->capacity) {
        size_t new_cap = list->capacity ? list->capacity * 2 : 64;
        Entry *new_items = realloc(list->items, new_cap * sizeof(Entry));
        if (!new_items) {
            perror("realloc");
            exit(EXIT_FAILURE);
        }
        list->items = new_items;
        list->capacity = new_cap;
    }
    list->items[list->count].section = xstrdup(section);
    list->items[list->count].key = xstrdup(key);
    list->items[list->count].value = xstrdup(value);
    list->count++;
}

static const char *list_get(const EntryList *list, const char *section, const char *key) {
    for (size_t i = 0; i < list->count; i++) {
        if (strcmp(list->items[i].section, section) == 0 &&
            strcmp(list->items[i].key, key) == 0) {
            return list->items[i].value;
        }
    }
    return NULL;
}

static void list_free(EntryList *list) {
    for (size_t i = 0; i < list->count; i++) {
        free(list->items[i].section);
        free(list->items[i].key);
        free(list->items[i].value);
    }
    free(list->items);
}

int main(int argc, char **argv) {
    if (argc < 3) {
        fprintf(stderr, "Usage: %s <ini_file> <queries_file>\n", argc > 0 ? argv[0] : "prog");
        return EXIT_FAILURE;
    }

    FILE *ini_fp = fopen(argv[1], "r");
    if (!ini_fp) {
        perror("fopen ini");
        return EXIT_FAILURE;
    }

    EntryList entries = {NULL, 0, 0};
    char *current_section = xstrdup("");
    char *line = NULL;
    size_t cap = 0;
    ssize_t nread;

    while ((nread = getline(&line, &cap, ini_fp)) != -1) {
        (void)nread;
        char *s = trim_inplace(line);
        if (*s == '\0' || *s == '#') {
            continue;
        }
        size_t len = strlen(s);
        if (s[0] == '[' && s[len - 1] == ']') {
            s[len - 1] = '\0';
            char *sec = trim_inplace(s + 1);
            free(current_section);
            current_section = xstrdup(sec);
            continue;
        }
        char *eq = strchr(s, '=');
        if (eq) {
            *eq = '\0';
            char *key = trim_inplace(s);
            char *val = trim_inplace(eq + 1);
            list_set(&entries, current_section, key, val);
        }
    }
    fclose(ini_fp);

    FILE *q_fp = fopen(argv[2], "r");
    if (!q_fp) {
        perror("fopen queries");
        free(line);
        free(current_section);
        list_free(&entries);
        return EXIT_FAILURE;
    }

    while ((nread = getline(&line, &cap, q_fp)) != -1) {
        (void)nread;
        char *q = trim_inplace(line);
        if (*q == '\0') {
            continue;
        }
        char *dot = strchr(q, '.');
        if (!dot) {
            printf("%s=MISSING\n", q);
            continue;
        }
        *dot = '\0';
        const char *sec = q;
        const char *key = dot + 1;
        const char *val = list_get(&entries, sec, key);
        if (val) {
            printf("%s.%s=%s\n", sec, key, val);
        } else {
            printf("%s.%s=MISSING\n", sec, key);
        }
    }

    fclose(q_fp);
    free(line);
    free(current_section);
    list_free(&entries);
    return EXIT_SUCCESS;
}
