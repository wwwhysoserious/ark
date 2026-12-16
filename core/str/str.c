//@str_cmp inc=<string.h> deps=str
static int ak_str_cmp(ak_str a, ak_str b) {
    int64_t m = a.n < b.n ? a.n : b.n;
    int c = m > 0 ? memcmp(a.p, b.p, (size_t)m) : 0;
    if (c != 0) return c;
    return (a.n > b.n) - (a.n < b.n);
}

//@str_eq inc=<string.h>,<stdbool.h> deps=str
static bool ak_str_eq(ak_str a, ak_str b) {
    return a.n == b.n && (a.n == 0 || memcmp(a.p, b.p, (size_t)a.n) == 0);
}

//@str_cat inc=<string.h> deps=str,arena
static ak_str ak_str_cat(ak_str a, ak_str b) {
    int64_t n = a.n + b.n;
    uint8_t *p = (uint8_t *)ak_alloc(ak_amb, (size_t)n + 1);
    if (a.n > 0) memcpy(p, a.p, (size_t)a.n);
    if (b.n > 0) memcpy(p + a.n, b.p, (size_t)b.n);
    p[n] = 0;
    return (ak_str){p, n, n};
}

//@str_in inc=<string.h>,<stdbool.h> deps=str
static bool ak_byte_in_str(uint8_t c, ak_str s) {
    return s.n > 0 && memchr(s.p, c, (size_t)s.n) != NULL;
}

//@cstr inc=<string.h> deps=str,arena
static char *ak_cstr(ak_str s) {
    char *p = (char *)ak_alloc(ak_amb, (size_t)s.n + 1);
    if (s.n > 0) memcpy(p, s.p, (size_t)s.n);
    p[s.n] = 0;
    return p;
}

//@sb inc=<string.h> deps=str,arena
typedef struct {
    uint8_t *p;
    int64_t n;
    int64_t cap;
} ak_sbuf;

static void ak_sb_grow(ak_sbuf *b, int64_t add) {
    if (b->n + add + 1 <= b->cap) return;
    int64_t cap = b->cap ? b->cap * 2 : 64;
    while (cap < b->n + add + 1) cap *= 2;
    uint8_t *np = (uint8_t *)ak_alloc(ak_amb, (size_t)cap);
    if (b->n > 0) memcpy(np, b->p, (size_t)b->n);
    b->p = np;
    b->cap = cap;
}

static void ak_sb_bytes(ak_sbuf *b, const void *s, int64_t n) {
    if (!s || n <= 0) return;
    ak_sb_grow(b, n);
    memmove(b->p + b->n, s, (size_t)n);
    b->n += n;
}

static ak_str ak_sb_end(ak_sbuf *b) {
    ak_sb_grow(b, 0);
    b->p[b->n] = 0;
    return (ak_str){b->p, b->n, b->cap};
}

//@sb_str deps=sb
static void ak_sb_str(ak_sbuf *b, ak_str s) {
    ak_sb_bytes(b, s.p, s.n);
}

//@sb_i64 inc=<stdio.h>,<inttypes.h> deps=sb
static void ak_sb_i64(ak_sbuf *b, int64_t v) {
    char tmp[32];
    int k = snprintf(tmp, sizeof(tmp), "%" PRId64, v);
    if (k > 0) ak_sb_bytes(b, tmp, k);
}

//@sb_u64 inc=<stdio.h>,<inttypes.h> deps=sb
static void ak_sb_u64(ak_sbuf *b, uint64_t v) {
    char tmp[32];
    int k = snprintf(tmp, sizeof(tmp), "%" PRIu64, v);
    if (k > 0) ak_sb_bytes(b, tmp, k);
}

//@sb_real inc=<stdio.h> deps=sb
static void ak_sb_real(ak_sbuf *b, double v, const char *fmt) {
    char tmp[64];
    int k = snprintf(tmp, sizeof(tmp), fmt, v);
    if (k > 0) ak_sb_bytes(b, tmp, k);
}

//@sb_bool inc=<stdbool.h> deps=sb
static void ak_sb_bool(ak_sbuf *b, bool v) {
    if (v) ak_sb_bytes(b, "true", 4);
    else ak_sb_bytes(b, "false", 5);
}

//@digit inc=<stdbool.h>,<stdint.h>
static bool ak_digit(uint8_t c) {
    return c >= '0' && c <= '9';
}

//@alpha inc=<stdbool.h>,<stdint.h>
static bool ak_alpha(uint8_t c) {
    return (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z');
}

//@word inc=<stdbool.h>,<stdint.h>
static bool ak_word(uint8_t c) {
    return (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') || (c >= '0' && c <= '9');
}

//@upper inc=<stdint.h> deps=str
static ak_str ak_upper(ak_str b) {
    for (int64_t i = 0; i < b.n; i++) {
        if (b.p[i] >= 'a' && b.p[i] <= 'z') b.p[i] = (uint8_t)(b.p[i] - 32);
    }
    return b;
}

//@lower inc=<stdint.h> deps=str,arena
static ak_str ak_lower(ak_str s) {
    if (s.n <= 0) return (ak_str){NULL, 0, 0};
    uint8_t *p = (uint8_t *)ak_alloc(ak_amb, (size_t)s.n + 1);
    for (int64_t i = 0; i < s.n; i++) {
        uint8_t c = s.p[i];
        p[i] = (c >= 'A' && c <= 'Z') ? (uint8_t)(c + 32) : c;
    }
    p[s.n] = 0;
    return (ak_str){p, s.n, s.n};
}

//@trim inc=<stdint.h> deps=str
static ak_str ak_trim(ak_str s) {
    int64_t a = 0, b = s.n;
    while (a < b && (s.p[a] == ' ' || s.p[a] == '\t' || s.p[a] == '\n' || s.p[a] == '\r')) a++;
    while (b > a && (s.p[b - 1] == ' ' || s.p[b - 1] == '\t' || s.p[b - 1] == '\n' || s.p[b - 1] == '\r')) b--;
    return (ak_str){s.p + a, b - a, 0};
}

//@lines inc=<stdint.h> deps=str,arena types=sl_str
static ak_sl_str ak_lines(ak_str s) {
    if (s.n == 0) return (ak_sl_str){NULL, 0, 0};
    int64_t cnt = 0;
    int64_t i = 0;
    while (i < s.n) {
        cnt++;
        while (i < s.n && s.p[i] != '\n') i++;
        if (i < s.n && s.p[i] == '\n') i++;
    }
    ak_str *arr = (ak_str *)ak_alloc(ak_amb, (size_t)cnt * sizeof(ak_str));
    int64_t k = 0;
    i = 0;
    while (i < s.n) {
        int64_t st = i;
        while (i < s.n && s.p[i] != '\n') i++;
        int64_t en = i;
        if (en > st && s.p[en - 1] == '\r') en--;
        arr[k++] = (ak_str){s.p + st, en - st, 0};
        if (i < s.n && s.p[i] == '\n') i++;
    }
    return (ak_sl_str){arr, k, cnt};
}

//@split inc=<stdint.h>,<string.h> deps=str,arena types=sl_str
static ak_sl_str ak_split(ak_str s, ak_str sep) {
    if (sep.n == 0) {
        int64_t cnt = 0, i = 0;
        while (i < s.n) {
            while (i < s.n && (s.p[i] == ' ' || s.p[i] == '\t' || s.p[i] == '\r' || s.p[i] == '\n')) i++;
            if (i >= s.n) break;
            cnt++;
            while (i < s.n && !(s.p[i] == ' ' || s.p[i] == '\t' || s.p[i] == '\r' || s.p[i] == '\n')) i++;
        }
        if (cnt == 0) return (ak_sl_str){NULL, 0, 0};
        ak_str *arr = (ak_str *)ak_alloc(ak_amb, (size_t)cnt * sizeof(ak_str));
        int64_t k = 0;
        i = 0;
        while (i < s.n) {
            while (i < s.n && (s.p[i] == ' ' || s.p[i] == '\t' || s.p[i] == '\r' || s.p[i] == '\n')) i++;
            if (i >= s.n) break;
            int64_t st = i;
            while (i < s.n && !(s.p[i] == ' ' || s.p[i] == '\t' || s.p[i] == '\r' || s.p[i] == '\n')) i++;
            arr[k++] = (ak_str){s.p + st, i - st, 0};
        }
        return (ak_sl_str){arr, k, cnt};
    }
    int64_t cnt = 1, i = 0;
    while (i + sep.n <= s.n) {
        if (memcmp(s.p + i, sep.p, (size_t)sep.n) == 0) {
            cnt++;
            i += sep.n;
        } else {
            i++;
        }
    }
    ak_str *arr = (ak_str *)ak_alloc(ak_amb, (size_t)cnt * sizeof(ak_str));
    int64_t k = 0, st = 0;
    i = 0;
    while (i + sep.n <= s.n) {
        if (memcmp(s.p + i, sep.p, (size_t)sep.n) == 0) {
            arr[k++] = (ak_str){s.p + st, i - st, 0};
            i += sep.n;
            st = i;
        } else {
            i++;
        }
    }
    arr[k++] = (ak_str){s.p + st, s.n - st, 0};
    return (ak_sl_str){arr, k, cnt};
}

//@join inc=<stdint.h>,<string.h> deps=str,arena types=sl_str
static ak_str ak_join(ak_sl_str parts, ak_str sep) {
    if (parts.n <= 0) return (ak_str){NULL, 0, 0};
    int64_t total = sep.n * (parts.n - 1);
    for (int64_t i = 0; i < parts.n; i++) total += parts.p[i].n;
    uint8_t *p = (uint8_t *)ak_alloc(ak_amb, (size_t)total + 1);
    int64_t off = 0;
    for (int64_t i = 0; i < parts.n; i++) {
        if (i > 0 && sep.n > 0) {
            memcpy(p + off, sep.p, (size_t)sep.n);
            off += sep.n;
        }
        if (parts.p[i].n > 0) {
            memcpy(p + off, parts.p[i].p, (size_t)parts.p[i].n);
            off += parts.p[i].n;
        }
    }
    p[off] = 0;
    return (ak_str){p, off, off};
}

//@to_str_i64 inc=<stdio.h>,<inttypes.h>,<string.h> deps=str,arena
static ak_str ak_to_str_i64(int64_t v) {
    char tmp[32];
    int k = snprintf(tmp, sizeof(tmp), "%" PRId64, v);
    uint8_t *p = (uint8_t *)ak_alloc(ak_amb, (size_t)k + 1);
    if (k > 0) memcpy(p, tmp, (size_t)k);
    p[k] = 0;
    return (ak_str){p, (int64_t)k, (int64_t)k};
}

//@to_str_u64 inc=<stdio.h>,<inttypes.h>,<string.h> deps=str,arena
static ak_str ak_to_str_u64(uint64_t v) {
    char tmp[32];
    int k = snprintf(tmp, sizeof(tmp), "%" PRIu64, v);
    uint8_t *p = (uint8_t *)ak_alloc(ak_amb, (size_t)k + 1);
    if (k > 0) memcpy(p, tmp, (size_t)k);
    p[k] = 0;
    return (ak_str){p, (int64_t)k, (int64_t)k};
}

//@to_str_real inc=<stdio.h>,<string.h> deps=str,arena
static ak_str ak_to_str_real(double v) {
    char tmp[64];
    int k = snprintf(tmp, sizeof(tmp), "%g", v);
    uint8_t *p = (uint8_t *)ak_alloc(ak_amb, (size_t)k + 1);
    if (k > 0) memcpy(p, tmp, (size_t)k);
    p[k] = 0;
    return (ak_str){p, (int64_t)k, (int64_t)k};
}

//@to_str_bool inc=<stdbool.h> deps=str
static ak_str ak_to_str_bool(bool v) {
    return v ? (ak_str){(uint8_t *)"true", 4, 0} : (ak_str){(uint8_t *)"false", 5, 0};
}

//@parse_i64 inc=<stdlib.h>,<string.h>,<errno.h>,<stdint.h> deps=str types=res_i64
static ak_res_i64 ak_parse_i64(ak_str s) {
    ak_res_i64 r = {0, 0};
    if (s.n <= 0 || s.n >= 64) { r.err = 1; return r; }
    char buf[64];
    memcpy(buf, s.p, (size_t)s.n);
    buf[s.n] = 0;
    char *end = NULL;
    errno = 0;
    long long v = strtoll(buf, &end, 10);
    if (errno != 0 || end == buf || *end != 0) { r.err = 1; return r; }
    r.v = (int64_t)v;
    return r;
}

//@parse_int inc=<stdint.h> deps=parse_i64 types=res_i32
static ak_res_i32 ak_parse_int(ak_str s) {
    ak_res_i64 t = ak_parse_i64(s);
    ak_res_i32 r = {t.err, (int32_t)t.v};
    return r;
}

//@parse_u64 inc=<stdlib.h>,<string.h>,<errno.h>,<stdint.h> deps=str types=res_u64
static ak_res_u64 ak_parse_u64(ak_str s) {
    ak_res_u64 r = {0, 0};
    if (s.n <= 0 || s.n >= 64 || s.p[0] == '-') { r.err = 1; return r; }
    char buf[64];
    memcpy(buf, s.p, (size_t)s.n);
    buf[s.n] = 0;
    char *end = NULL;
    errno = 0;
    unsigned long long v = strtoull(buf, &end, 10);
    if (errno != 0 || end == buf || *end != 0) { r.err = 1; return r; }
    r.v = (uint64_t)v;
    return r;
}

//@parse_uint inc=<stdint.h> deps=parse_u64 types=res_u32
static ak_res_u32 ak_parse_uint(ak_str s) {
    ak_res_u64 t = ak_parse_u64(s);
    ak_res_u32 r = {t.err, (uint32_t)t.v};
    return r;
}

//@parse_byte inc=<stdint.h> deps=parse_i64 types=res_u8
static ak_res_u8 ak_parse_byte(ak_str s) {
    ak_res_i64 t = ak_parse_i64(s);
    ak_res_u8 r = {t.err || t.v < 0 || t.v > 255, (uint8_t)t.v};
    return r;
}

//@parse_real inc=<stdlib.h>,<string.h>,<errno.h> deps=str types=res_f64
static ak_res_f64 ak_parse_real(ak_str s) {
    ak_res_f64 r = {0, 0.0};
    if (s.n <= 0 || s.n >= 128) { r.err = 1; return r; }
    char buf[128];
    memcpy(buf, s.p, (size_t)s.n);
    buf[s.n] = 0;
    char *end = NULL;
    errno = 0;
    double v = strtod(buf, &end);
    if (errno != 0 || end == buf || *end != 0) { r.err = 1; return r; }
    r.v = v;
    return r;
}
