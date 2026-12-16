//@args inc=<string.h> deps=str,arena types=sl_str
static ak_sl_str ak_args;

static void ak_init_args(int argc, char **argv) {
    ak_str *p = (ak_str *)ak_alloc(&ak_def_arena, (size_t)argc * sizeof(ak_str));
    for (int i = 0; i < argc; i++) {
        p[i] = (ak_str){(uint8_t *)argv[i], (int64_t)strlen(argv[i]), 0};
    }
    ak_args = (ak_sl_str){p, (int64_t)argc, (int64_t)argc};
}

//@listen inc=<sys/socket.h>,<netinet/in.h>,<unistd.h>,<string.h> types=res_i32
static ak_res_i32 ak_listen(int32_t port) {
    ak_res_i32 r = {0, -1};
    int s = socket(AF_INET, SOCK_STREAM, 0);
    if (s < 0) { r.err = 1; return r; }
    int opt = 1;
    setsockopt(s, SOL_SOCKET, SO_REUSEADDR, &opt, sizeof(opt));
    struct sockaddr_in addr;
    memset(&addr, 0, sizeof(addr));
    addr.sin_family = AF_INET;
    addr.sin_addr.s_addr = htonl(INADDR_ANY);
    addr.sin_port = htons((uint16_t)port);
    if (bind(s, (struct sockaddr *)&addr, sizeof(addr)) < 0 || listen(s, 128) < 0) {
        close(s);
        r.err = 1;
        return r;
    }
    r.v = (int32_t)s;
    return r;
}

//@accept inc=<sys/socket.h> types=res_i32
static ak_res_i32 ak_accept(int32_t s) {
    ak_res_i32 r = {0, -1};
    int c = accept(s, NULL, NULL);
    if (c < 0) { r.err = 1; return r; }
    r.v = (int32_t)c;
    return r;
}

//@recv inc=<sys/socket.h> deps=str types=res_i32
static ak_res_i32 ak_recv(int32_t c, ak_str b) {
    ak_res_i32 r = {0, 0};
    ssize_t n = recv(c, b.p, (size_t)b.n, 0);
    if (n < 0) { r.err = 1; return r; }
    r.v = (int32_t)n;
    return r;
}

//@send inc=<sys/socket.h> deps=str types=res_void
static ak_res_void ak_send(int32_t c, ak_str b) {
    ak_res_void r = {0};
    int64_t off = 0;
    while (off < b.n) {
        ssize_t n = send(c, b.p + off, (size_t)(b.n - off), 0);
        if (n <= 0) { r.err = 1; return r; }
        off += (int64_t)n;
    }
    return r;
}
