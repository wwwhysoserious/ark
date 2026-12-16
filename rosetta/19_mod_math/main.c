#include <stdio.h>
#include <stdlib.h>

typedef struct {
    double x, y;
} Vec2;

static Vec2 v_add(Vec2 a, Vec2 b) { return (Vec2){a.x + b.x, a.y + b.y}; }
static double v_dot(Vec2 a, Vec2 b) { return a.x * b.x + a.y * b.y; }
static double v_norm2(Vec2 v) { return v.x * v.x + v.y * v.y; }
static double clamp(double x, double lo, double hi) {
    if (x < lo) return lo;
    if (x > hi) return hi;
    return x;
}

int main(int argc, char **argv) {
    if (argc < 2) {
        fprintf(stderr, "usage: mod_math <file>\n");
        return 1;
    }
    FILE *f = fopen(argv[1], "r");
    if (!f) return 1;
    Vec2 a, b;
    double sum_n2 = 0.0;
    int cnt = 0;
    while (fscanf(f, "%lf %lf %lf %lf", &a.x, &a.y, &b.x, &b.y) == 4) {
        Vec2 s = v_add(a, b);
        double d = v_dot(a, b);
        double cd = clamp(d, -10.0, 20.0);
        double n2 = v_norm2(s);
        sum_n2 += n2;
        cnt++;
        printf("sum=(%.2f,%.2f) dot=%.2f clamped=%.2f norm2=%.2f\n", s.x, s.y, d, cd, n2);
    }
    fclose(f);
    printf("mean_norm2=%.2f\n", cnt ? sum_n2 / cnt : 0.0);
    return 0;
}
