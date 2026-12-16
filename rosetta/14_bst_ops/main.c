#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef struct Node {
    int key;
    struct Node *l, *r;
} Node;

static Node *insert(Node *n, int k) {
    if (!n) {
        Node *x = calloc(1, sizeof(Node));
        x->key = k;
        return x;
    }
    if (k < n->key) n->l = insert(n->l, k);
    else if (k > n->key) n->r = insert(n->r, k);
    return n;
}

static int find(const Node *n, int k) {
    while (n) {
        if (k == n->key) return 1;
        n = k < n->key ? n->l : n->r;
    }
    return 0;
}

static int height(const Node *n) {
    if (!n) return 0;
    int a = height(n->l), b = height(n->r);
    return 1 + (a > b ? a : b);
}

static int count(const Node *n) {
    if (!n) return 0;
    return 1 + count(n->l) + count(n->r);
}

static void print_inorder(const Node *n, int *first) {
    if (!n) return;
    print_inorder(n->l, first);
    if (!*first) printf(",");
    printf("%d", n->key);
    *first = 0;
    print_inorder(n->r, first);
}

static void free_tree(Node *n) {
    if (!n) return;
    free_tree(n->l);
    free_tree(n->r);
    free(n);
}

int main(int argc, char **argv) {
    if (argc < 2) {
        fprintf(stderr, "usage: bst <file>\n");
        return 1;
    }
    FILE *f = fopen(argv[1], "r");
    if (!f) return 1;
    Node *root = NULL;
    char op[32];
    while (fscanf(f, "%31s", op) == 1) {
        if (strcmp(op, "INS") == 0) {
            int k;
            if (fscanf(f, "%d", &k) == 1) root = insert(root, k);
        } else if (strcmp(op, "FIND") == 0) {
            int k;
            if (fscanf(f, "%d", &k) == 1) printf("find %d: %s\n", k, find(root, k) ? "true" : "false");
        } else if (strcmp(op, "HEIGHT") == 0) {
            printf("height=%d\n", height(root));
        } else if (strcmp(op, "COUNT") == 0) {
            printf("count=%d\n", count(root));
        } else if (strcmp(op, "INORDER") == 0) {
            int first = 1;
            printf("inorder=");
            print_inorder(root, &first);
            printf("\n");
        }
    }
    fclose(f);
    free_tree(root);
    return 0;
}
