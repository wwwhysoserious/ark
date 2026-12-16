//@map_hash_str inc=<stdint.h> deps=str
static inline uint64_t ak_hash_str(ak_str s) {
    uint64_t h = 14695981039346656037ULL;
    for (int64_t i = 0; i < s.n; i++) {
        h ^= (uint64_t)s.p[i];
        h *= 1099511628211ULL;
    }
    return h;
}

//@map_hash_u64 inc=<stdint.h>
static inline uint64_t ak_hash_u64(uint64_t x) {
    x += 0x9e3779b97f4a7c15ULL;
    x = (x ^ (x >> 30)) * 0xbf58476d1ce4e5b9ULL;
    x = (x ^ (x >> 27)) * 0x94d049bb133111ebULL;
    return x ^ (x >> 31);
}
