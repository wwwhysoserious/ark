#include <math.h>
#include <stdio.h>
#include <stdlib.h>

typedef struct {
    double lat;
    double lon;
} Coord;

static const double PI = 3.14159265358979323846;
static const double R_KM = 6371.0;

static double rad(double deg) {
    return deg * PI / 180.0;
}

static double haversine(Coord a, Coord b) {
    double dlat = rad(b.lat - a.lat);
    double dlon = rad(b.lon - a.lon);
    double la1 = rad(a.lat), la2 = rad(b.lat);
    double s1 = sin(dlat / 2.0), s2 = sin(dlon / 2.0);
    double h = s1 * s1 + cos(la1) * cos(la2) * s2 * s2;
    return 2.0 * R_KM * atan2(sqrt(h), sqrt(1.0 - h));
}

int main(int argc, char **argv) {
    if (argc < 2) {
        fprintf(stderr, "usage: haversine <file>\n");
        return 1;
    }
    FILE *f = fopen(argv[1], "r");
    if (!f) return 1;
    char n1[64], n2[64];
    Coord a, b;
    double tot = 0.0;
    while (fscanf(f, "%63s %lf %lf %63s %lf %lf", n1, &a.lat, &a.lon, n2, &b.lat, &b.lon) == 6) {
        double d = haversine(a, b);
        tot += d;
        printf("%s->%s: %.2f km\n", n1, n2, d);
    }
    fclose(f);
    printf("total: %.2f km\n", tot);
    return 0;
}
