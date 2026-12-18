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
int browser_main(int width, int height);
int poll_input(struct NhEvent *);
int present(void);
int blit(int x, int y, int width, int height, const uint32_t *pixels);
int dns(const char *name, unsigned count, uint32_t *address);
int tcp_open(uint32_t ip, unsigned port);
int tcp_write(int fd, const char *data, unsigned length);
int tcp_read(int fd, char *bytes, unsigned length);
void tcp_close(int fd);
int idle(void);
#ifdef __cplusplus
}
#endif
#endif
