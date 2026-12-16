//@print_str inc=<stdio.h> deps=str
static void ak_print_str(ak_str s) {
    if (s.n > 0) fwrite(s.p, 1, (size_t)s.n, stdout);
    putchar('\n');
}

//@print_i64 inc=<stdio.h>,<inttypes.h>
static void ak_print_i64(int64_t v) {
    printf("%" PRId64 "\n", v);
}

//@print_u64 inc=<stdio.h>,<inttypes.h>
static void ak_print_u64(uint64_t v) {
    printf("%" PRIu64 "\n", v);
}

//@print_real inc=<stdio.h>
static void ak_print_real(double v) {
    printf("%g\n", v);
}

//@print_bool inc=<stdio.h>,<stdbool.h>
static void ak_print_bool(bool v) {
    puts(v ? "true" : "false");
}

//@eprint_str inc=<stdio.h> deps=str
static void ak_eprint_str(ak_str s) {
    if (s.n > 0) fwrite(s.p, 1, (size_t)s.n, stderr);
    fputc('\n', stderr);
}

//@read inc=<stdio.h>,<string.h>,<stdlib.h> deps=str,arena types=res_str
static ak_res_str ak_read(ak_str path) {
    ak_res_str r = {0, {0, 0, 0}};
    char *cp = (char *)ak_alloc(ak_amb, (size_t)path.n + 1);
    if (path.n > 0) memcpy(cp, path.p, (size_t)path.n);
    cp[path.n] = 0;
    FILE *f = fopen(cp, "rb");
    if (!f) { r.err = 1; return r; }
    if (fseek(f, 0, SEEK_END) != 0) { fclose(f); r.err = 1; return r; }
    long sz = ftell(f);
    if (sz < 0) { fclose(f); r.err = 1; return r; }
    rewind(f);
    uint8_t *buf = (uint8_t *)ak_alloc(ak_amb, (size_t)sz + 1);
    size_t got = sz > 0 ? fread(buf, 1, (size_t)sz, f) : 0;
    fclose(f);
    buf[got] = 0;
    r.v = (ak_str){buf, (int64_t)got, (int64_t)got};
    return r;
}

//@write inc=<stdio.h>,<string.h> deps=str,arena types=sl_str;res_void
static ak_res_void ak_write(ak_str path, ak_sl_str parts) {
    ak_res_void r = {0};
    char *cp = (char *)ak_alloc(ak_amb, (size_t)path.n + 1);
    if (path.n > 0) memcpy(cp, path.p, (size_t)path.n);
    cp[path.n] = 0;
    FILE *f = fopen(cp, "wb");
    if (!f) { r.err = 1; return r; }
    for (int64_t i = 0; i < parts.n; i++) {
        ak_str s = parts.p[i];
        if (s.n > 0 && fwrite(s.p, 1, (size_t)s.n, f) != (size_t)s.n) {
            fclose(f);
            r.err = 1;
            return r;
        }
    }
    if (fclose(f) != 0) r.err = 1;
    return r;
}

//@close inc=<unistd.h>
static void ak_close(int32_t fd) {
    close(fd);
}
