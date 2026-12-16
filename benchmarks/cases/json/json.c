#include <ctype.h>
#include <stdio.h>
#include <string.h>

static const char *s;
static long n, sum;

static int peek(void) {
    while (*s == ' ') s++;
    return *s;
}

static int eat(int c) {
    if (peek() != c) return -1;
    s++;
    return 0;
}

static int string(void) {
    if (eat('"') < 0) return -1;
    while (*s && *s != '"') s++;
    return eat('"');
}

static int value(void) {
    int c = peek();
    n++;
    if (c && strchr("[{", c)) {
        int stop = c == '[' ? ']' : '}';
        s++;
        if (peek() != stop)
            do {
                if (c == '{' && (string() < 0 || eat(':') < 0)) return -1;
                if (value() < 0) return -1;
            } while (peek() == ',' && s++);
        return eat(stop);
    }
    if (c == '"') return string();
    if (c == '-' || isdigit(c)) {
        int neg = c == '-';
        long v = 0;
        s += neg;
        while (isdigit((unsigned char)*s)) v = v * 10 + *s++ - '0';
        sum += neg ? -v : v;
        return 0;
    }
    if (!isalpha(c)) return -1;
    while (isalpha((unsigned char)*s)) s++;
    return 0;
}

int main(void) {
    const char *docs[] = {"{\"a\": [1, 2, {\"b\": null}], \"c\": \"x\", \"d\": -4, \"e\": true}", "[1, 2,"};
    for (int i = 0; i < 2; i++) {
        s = docs[i];
        n = sum = 0;
        if (value() < 0) puts("invalid");
        else printf("values=%ld sum=%ld\n", n, sum);
    }
    return 0;
}
