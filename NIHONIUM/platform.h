#ifndef NH_PLATFORM_H
#define NH_PLATFORM_H
#include <stddef.h>
#ifdef __cplusplus
// Keep hosted C++ library headers out of the freestanding target.
using uint8_t = __UINT8_TYPE__;
using uint16_t = __UINT16_TYPE__;
using uint32_t = __UINT32_TYPE__;
using uint64_t = __UINT64_TYPE__;
using int64_t = __INT64_TYPE__;
extern "C" {
#endif
struct NhEvent {
    int type, buttons, x, y, value;
};
int browser_main(int width, int height, int game);
int poll_input(struct NhEvent *);
int present(uint32_t *frame);
#ifdef NH_TLS
const char *tls_exchange(int fd, const char *host, const char *request, unsigned length,
                         char *reply, unsigned cap, size_t *bytes);
#endif
int blit(int x, int y, int width, int height, const uint32_t *pixels);
int dns(const char *name, unsigned count, uint32_t *address);
int tcp_open(uint32_t ip, unsigned port);
int tcp_write(int fd, const char *data, unsigned length);
int tcp_read(int fd, char *bytes, unsigned length);
void tcp_close(int fd);
int idle(void);
#ifdef __cplusplus
}
// Only the decoded Document survives a navigation. The input and the display
// are used in separate phases, so they can share the same fixed memory.
union Workspace {
    struct {
        char wire[32768 + 8192 + 1];
        union {
            char header[8193];
#ifdef NH_TLS
            uint16_t chars[16384];
#else
            uint16_t chars[32768];
#endif
        } parsing;
    } input;
    uint32_t canvas[160 * 120];
};
static Workspace workspace;
#endif
#endif
