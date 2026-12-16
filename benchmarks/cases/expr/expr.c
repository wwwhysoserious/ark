#include <ctype.h>
#include <stdio.h>

static const char *s;

static long expr(int min);

static long atom(void) {
    if (*s == '(') {
        s++;
        long v = expr(1);
        s++;
        return v;
    }
    long v = 0;
    while (isdigit((unsigned char)*s)) v = v * 10 + *s++ - '0';
    return v;
}

static long expr(int min) {
    long v = atom();
    for (;;) {
        char c = *s;
        int p = c == '+' || c == '-' ? 1 : c == '*' || c == '/' ? 2 : 0;
        if (p < min) return v;
        s++;
        long r = expr(p + 1);
        v = c == '+' ? v + r : c == '-' ? v - r : c == '*' ? v * r : v / r;
    }
}

int main(void) {
    const char *tests[] = {"1+2*3", "(1+2)*3", "10/(5-3)*4", "2*(3+4)*5-6"};
    for (int i = 0; i < 4; i++) {
        s = tests[i];
        printf("%s = %ld\n", tests[i], expr(1));
    }
    return 0;
}
