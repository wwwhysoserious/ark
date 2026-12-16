#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef struct {
    char **data;
    size_t len, cap;
} StrVec;

static int vec_has(const StrVec *v, const char *s) {
    for (size_t i = 0; i < v->len; i++) {
        if (strcmp(v->data[i], s) == 0) return 1;
    }
    return 0;
}

static void vec_add(StrVec *v, const char *s) {
    if (v->len == v->cap) {
        v->cap = v->cap ? v->cap * 2 : 16;
        v->data = realloc(v->data, v->cap * sizeof(char *));
    }
    v->data[v->len++] = strdup(s);
}

static void read_set(const char *path, StrVec *v) {
    FILE *f = fopen(path, "r");
    if (!f) exit(1);
    char *line = NULL;
    size_t cap = 0;
    ssize_t len;
    while ((len = getline(&line, &cap, f)) != -1) {
        while (len > 0 && (line[len - 1] == '\n' || line[len - 1] == '\r')) line[--len] = '\0';
        if (len > 0 && !vec_has(v, line)) vec_add(v, line);
    }
    free(line);
    fclose(f);
}

static int cmp_str(const void *a, const void *b) {
    return strcmp(*(const char *const *)a, *(const char *const *)b);
}

static void free_vec(StrVec *v) {
    for (size_t i = 0; i < v->len; i++) free(v->data[i]);
    free(v->data);
}

int main(int argc, char **argv) {
    if (argc < 3) {
        fprintf(stderr, "usage: diff_lines <a> <b>\n");
        return 1;
    }
    StrVec a = {0}, b = {0}, only_a = {0}, only_b = {0}, common = {0};
    read_set(argv[1], &a);
    read_set(argv[2], &b);
    for (size_t i = 0; i < a.len; i++) {
        if (vec_has(&b, a.data[i])) vec_add(&common, a.data[i]);
        else vec_add(&only_a, a.data[i]);
    }
    for (size_t i = 0; i < b.len; i++) {
        if (!vec_has(&a, b.data[i])) vec_add(&only_b, b.data[i]);
    }
    qsort(only_a.data, only_a.len, sizeof(char *), cmp_str);
    qsort(only_b.data, only_b.len, sizeof(char *), cmp_str);
    qsort(common.data, common.len, sizeof(char *), cmp_str);

    for (size_t i = 0; i < only_a.len; i++) printf("- %s\n", only_a.data[i]);
    for (size_t i = 0; i < only_b.len; i++) printf("+ %s\n", only_b.data[i]);
    for (size_t i = 0; i < common.len; i++) printf("= %s\n", common.data[i]);
    printf("only_a=%zu only_b=%zu common=%zu\n", only_a.len, only_b.len, common.len);
    printf("shared: ");
    for (size_t i = 0; i < common.len; i++) printf("%s%s", i ? ", " : "", common.data[i]);
    printf("\n");
    free_vec(&a); free_vec(&b); free_vec(&only_a); free_vec(&only_b); free_vec(&common);
    return 0;
}
