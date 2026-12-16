#include <stdio.h>
#include <stdlib.h>

typedef struct Node {
    int key;
    struct Node *l, *r;
} Node;

static Node *insert(Node *n, int k) {
    if (!n) {
        n = calloc(1, sizeof *n);
        n->key = k;
        return n;
    }
    if (k < n->key) n->l = insert(n->l, k);
    else if (k > n->key) n->r = insert(n->r, k);
    return n;
}

static int height(Node *n) {
    if (!n) return 0;
    int a = height(n->l), b = height(n->r);
    return 1 + (a > b ? a : b);
}

static void walk(Node *n) {
    if (!n) return;
    walk(n->l);
    printf("%d\n", n->key);
    walk(n->r);
}

static void drop(Node *n) {
    if (!n) return;
    drop(n->l);
    drop(n->r);
    free(n);
}

int main(void) {
    int keys[] = {50, 30, 70, 20, 40, 60, 80, 30};
    Node *root = NULL;
    for (int i = 0; i < 8; i++) root = insert(root, keys[i]);
    walk(root);
    printf("height=%d\n", height(root));
    drop(root);
    return 0;
}
