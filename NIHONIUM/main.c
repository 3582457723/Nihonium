// The only code using the ALTOS kernel ABI. No remote display or host services.
#include "altos_game.h"
#include "platform.h"
static altos_widget_info_t screen;

static int game;
static uint64_t deadline;

int idle(void) { return (int)altos_app_wait(1); }
static int pointer_released;
static int read_event(struct NhEvent *out) {
    altos_widget_event_t e;
    int r = game ? (int)altos_game_poll(&e)
                 : (int)altos_user_call(ALTOS_USER_WIDGET_POLL, (uintptr_t)&e, 0);
    if (r == 1)
        *out = (struct NhEvent){(int)e.type, (int)e.buttons, e.x, e.y, e.value};
    return r == ALTOS_USER_EAGAIN ? 0 : r;
}
int poll_input(struct NhEvent *out) {
    if (pointer_released) {
        pointer_released = 0;
        *out = (struct NhEvent){ALTOS_WIDGET_POINTER, 0, 0, 0, 0};
        return 1;
    }
    return read_event(out);
}
int present(uint32_t *canvas) {
    if (!game)
        return 0;
    int64_t r;
    do {
        r = altos_game_present(canvas);
        if (r == ALTOS_USER_EAGAIN && idle() < 0)
            return -1;
    } while (r == ALTOS_USER_EAGAIN);
    return r < 0 ? -1 : 0;
}
int blit(int x, int y, int w, int h, const uint32_t *pixels) {
    if (w <= 0 || h <= 0 || x < 0 || y < 0 || w > (int)screen.width - x ||
        h > (int)screen.height - y)
        return -1;
    if (game)
        return 0;
    int max = (int)screen.max_pixels;
    int cols = w < max ? w : max;
    int rows = w > cols ? 1 : max / w;
    for (int j = 0; j < h; j += rows)
        for (int i = 0; i < w; i += cols) {
            altos_widget_rect_t rect = {x + i, y + j, w - i < cols ? w - i : cols,
                                        h - j < rows ? h - j : rows};
            int64_t r;
            do {
                r = altos_user_call(ALTOS_USER_WIDGET_BLIT, (uintptr_t)&rect,
                                    (uintptr_t)(pixels + j * w + i));
                if (r == ALTOS_USER_EAGAIN && idle() < 0)
                    return -1;
            } while (r == ALTOS_USER_EAGAIN);
            if (r < 0)
                return -1;
        }
    return 0;
}
static int wait_for_io(void) {
    struct NhEvent ev;
    int r = read_event(&ev);
    // Preserve a button release received while the original click is loading.
    if (r == 1 && ev.type == ALTOS_WIDGET_POINTER && !(ev.buttons & 1))
        pointer_released = 1;
    if (r < 0 || (r == 1 && ev.type == ALTOS_WIDGET_KEY && ev.value == 27))
        return -1;
    if (altos_game_ticks() >= deadline)
        return -1;
    return idle();
}
int dns(const char *name, unsigned len, uint32_t *ip) {
    deadline = altos_game_ticks() + ALTOS_USER_TIMER_HZ * 6;
    int64_t h = altos_user_call(ALTOS_USER_DNS_BEGIN, (uintptr_t)name, len);
    if (h < 0)
        return -1;
    altos_user_dns_result_t result = {0};
    for (;;) {
        int64_t r = altos_user_call(ALTOS_USER_DNS_READ, h, (uintptr_t)&result);
        if (r != ALTOS_USER_EAGAIN) {
            if (r < 0 || !result.count)
                return -1;
            *ip = result.ipv4[0];
            return 0;
        }
        if (wait_for_io() < 0) {
            altos_user_call(ALTOS_USER_DNS_READ, h, 0);
            return -1;
        }
    }
}
void tcp_close(int fd) { altos_user_call(ALTOS_USER_TCP_CLOSE, fd, 0); }
int tcp_open(uint32_t ip, unsigned port) {
    deadline = altos_game_ticks() + ALTOS_USER_TIMER_HZ * 15;
    int64_t fd = altos_user_call(ALTOS_USER_TCP_CONNECT, ip, port);
    if (fd < 0)
        return -1;
    for (;;) {
        int64_t r = altos_user_call(ALTOS_USER_TCP_POLL, fd, 0);
        if (r < 0 || (r & ALTOS_USER_TCP_HANGUP))
            break;
        if (r & ALTOS_USER_TCP_CONNECTED)
            return (int)fd;
        if (wait_for_io() < 0)
            break;
    }
    tcp_close((int)fd);
    return -1;
}
static int transfer(unsigned op, int fd, uintptr_t p, unsigned len) {
    if (len > ALTOS_USER_TCP_IO_MAX)
        len = ALTOS_USER_TCP_IO_MAX;
    while (altos_game_ticks() < deadline) {
        int64_t r = altos_user_call4(op, fd, p, len, 0);
        if (r != ALTOS_USER_EAGAIN)
            return r < 0 || r > len ? -1 : (int)r;
        if (wait_for_io() < 0)
            break;
    }
    return -1;
}
int tcp_write(int fd, const char *data, unsigned n) {
    while (n) {
        int r = transfer(ALTOS_USER_TCP_SEND, fd, (uintptr_t)data, n);
        if (r <= 0)
            return -1;
        data += r;
        n -= r;
    }
    return 0;
}
int tcp_read(int fd, char *bytes, unsigned n) {
    return transfer(ALTOS_USER_TCP_RECV, fd, (uintptr_t)bytes, n);
}
#ifdef NH_TLS
#include "tls.h"
static int cancelled(void) {
    struct NhEvent event;
    int result = read_event(&event);
    if (result == 1 && event.type == ALTOS_WIDGET_POINTER && !(event.buttons & 1))
        pointer_released = 1;
    return result < 0 || (result == 1 && event.type == ALTOS_WIDGET_KEY && event.value == 27);
}
const char *tls_exchange(int fd, const char *host, const char *request, unsigned length,
                         char *reply, unsigned cap, size_t *bytes) {
    int status = ab_tls_fetch(fd, host, request, length, reply, cap, bytes, deadline, cancelled);
    switch (status) {
    case 0:
        return NULL;
    case AB_TLS_CLOCK:
        return "時刻を確認できません";
    case AB_TLS_ENTROPY:
        return "乱数を取得できません";
    case AB_TLS_LIMIT:
        return "HTTPS 応答が大きすぎます";
    case AB_TLS_NAME:
        return "ドメイン名が必要です";
    case AB_TLS_CERT_NAME:
        return "証明書の名前が違います";
    case AB_TLS_CERT_TIME:
        return "証明書の有効期間外です";
    case AB_TLS_CERT_TRUST:
        return "証明書を信頼できません";
    case AB_TLS_IO:
        return "TLS 通信エラー";
    case AB_TLS_CANCEL:
        return "中止しました";
    default:
        return "TLS 検証に失敗しました";
    }
}
#endif
int main(void) {
    if (altos_user_call(ALTOS_USER_WIDGET_INFO, (uintptr_t)&screen, 0) < 0 || screen.width < 160 ||
        screen.height < 120) {
        game = 1;
        screen = (altos_widget_info_t){160, 120, ALTOS_WIDGET_PIXEL_XRGB8888, 512};
    }
    if (screen.pixel_format != ALTOS_WIDGET_PIXEL_XRGB8888 || !screen.max_pixels ||
        screen.width < 160 || screen.height < 120)
        return 1;
    if (screen.max_pixels > ALTOS_WIDGET_MAX_PIXELS)
        screen.max_pixels = ALTOS_WIDGET_MAX_PIXELS;
    if (screen.width > 1920)
        screen.width = 1920;
    if (screen.height > 1200)
        screen.height = 1200;
    return browser_main((int)screen.width, (int)screen.height, game);
}
