/* Nihonium Browser: freestanding ALTOS display and input client. */
#include "altos_game.h"
#include "splash.h"

#define HOST_IP 0x0a000202u /* QEMU user networking, host loopback */
#define PORT 11130
#define BATCH 24
#define IO_TIMEOUT (30u * ALTOS_USER_TIMER_HZ)

static altos_widget_info_t screen;
static uint32_t canvas[160 * 120], tile[512];
static int game;
static int64_t sock;
static uint64_t ticks(void) { return (uint64_t)altos_user_call(ALTOS_USER_TICKS, 0, 0); }
static int pause_tick(void) { return altos_app_wait(1) < 0 ? -1 : 0; }

static int transfer(unsigned op, void *buffer, unsigned size) {
    uint8_t *p = buffer;
    uint64_t start = ticks();
    while (size) {
        unsigned take = size > ALTOS_USER_TCP_IO_MAX ? ALTOS_USER_TCP_IO_MAX : size;
        int64_t n = altos_user_call4(op, sock, (uintptr_t)p, take, 0);
        if (n == ALTOS_USER_EAGAIN) {
            if (ticks() - start >= IO_TIMEOUT || pause_tick())
                return -1;
            continue;
        }
        if (n <= 0 || n > take)
            return -1;
        size -= (unsigned)n;
        p += n;
        start = ticks();
    }
    return 0;
}
static int send_bytes(void *p, unsigned n) { return transfer(ALTOS_USER_TCP_SEND, p, n); }
static int receive(void *p, unsigned n) { return transfer(ALTOS_USER_TCP_RECV, p, n); }
static int connect_host(void) {
    sock = altos_user_call(ALTOS_USER_TCP_CONNECT, HOST_IP, PORT);
    if (sock < 0)
        return -1;
    uint64_t start = ticks();
    while (ticks() - start < 5 * ALTOS_USER_TIMER_HZ) {
        int64_t state = altos_user_call(ALTOS_USER_TCP_POLL, sock, 0);
        if (state < 0 || (state & ALTOS_USER_TCP_HANGUP))
            return -1;
        if (state & ALTOS_USER_TCP_CONNECTED)
            return 0;
        if (pause_tick())
            return -1;
    }
    return -1;
}

static int display(unsigned x, unsigned y, unsigned w, unsigned h) {
    if (game) {
        for (unsigned j = 0; j < h; j++)
            memcpy(canvas + (y + j) * 160 + x, tile + j * w, w * 4);
        return 0;
    }
    /* A kernel may grant fewer than 512 pixels per call. */
    unsigned cols = w > screen.max_pixels ? screen.max_pixels : w;
    unsigned rows = w > cols ? 1 : screen.max_pixels / w;
    for (unsigned j = 0; j < h; j += rows)
        for (unsigned i = 0; i < w; i += cols) {
            altos_widget_rect_t r = {x + i, y + j, w - i < cols ? w - i : cols,
                                     h - j < rows ? h - j : rows};
            int64_t rc;
            do {
                rc = altos_user_call(ALTOS_USER_WIDGET_BLIT, (uintptr_t)&r,
                                     (uintptr_t)(tile + j * w + i));
                if (rc == ALTOS_USER_EAGAIN && pause_tick())
                    return -1;
            } while (rc == ALTOS_USER_EAGAIN);
            if (rc < 0)
                return -1;
        }
    return 0;
}
static int present(void) {
    if (!game)
        return 0;
    int64_t rc;
    do {
        rc = altos_game_present(canvas);
        if (rc == ALTOS_USER_EAGAIN && pause_tick())
            return -1;
    } while (rc == ALTOS_USER_EAGAIN);
    return rc < 0 ? -1 : 0;
}
static int event(altos_widget_event_t *e) {
    return game ? (int)altos_game_poll(e)
                : (int)altos_user_call(ALTOS_USER_WIDGET_POLL, (uintptr_t)e, 0);
}
static int splash(const char *msg, int dots) {
    unsigned scale = screen.width / 200;
    if (scale > screen.height / 140)
        scale = screen.height / 140;
    if (!scale)
        scale = 1;
    if (scale > 4)
        scale = 4;
    for (unsigned y = 0; y < screen.height; y += 16)
        for (unsigned x = 0; x < screen.width; x += 32) {
            unsigned w = screen.width - x, h = screen.height - y;
            if (w > 32)
                w = 32;
            if (h > 16)
                h = 16;
            for (unsigned j = 0; j < h; j++)
                for (unsigned i = 0; i < w; i++) {
                    int dx = (int)(x + i) - (int)screen.width / 2;
                    int dy = (int)(y + j) - (int)screen.height / 2;
                    tile[j * w + i] = splash_pixel(dx, dy, (int)scale, msg, dots);
                }
            if (display(x, y, w, h))
                return -1;
        }
    return present();
}

static int key(void) {
    altos_widget_event_t e;
    for (;;) {
        int rc = event(&e);
        if (rc == 1 && e.type == ALTOS_WIDGET_KEY)
            return e.value;
        if (rc < 0 && rc != ALTOS_USER_EAGAIN)
            return 27;
        if (rc != 1 && pause_tick())
            return 27;
    }
}
static int pair(void) {
    uint16_t hello[4] = {0x484e, 0x3130, (uint16_t)screen.width, (uint16_t)screen.height};
    uint8_t reply, code[6];
    if (send_bytes(hello, 8) || receive(&reply, 1) || reply != 'P')
        return -1;
    int n = 0;
    if (splash("ENTER HOST PIN", 0))
        return 1;
    while (n < 6) {
        int k = key();
        if (k == 27)
            return 1;
        if (k >= '0' && k <= '9')
            code[n++] = (uint8_t)k;
        else if ((k == 8 || k == 127) && n)
            --n;
        else
            continue;
        if (splash("ENTER HOST PIN", n))
            return 1;
    }
    if (send_bytes(code, 6) || receive(&reply, 1))
        return -1;
    if (reply != 'Y')
        return -2;
    return splash("STARTING", -1) ? 1 : 0;
}
static int frame(void) {
    uint16_t count;
    if (receive(&count, 2))
        return -1;
    if (count == 65535)
        return 1;
    if (count > ((screen.width + 31) / 32) * ((screen.height + 15) / 16))
        return -1;
    for (unsigned i = 0; i < count; i++) {
        struct {
            uint16_t x, y;
            uint8_t w, h;
            uint16_t bytes;
        } block;
        _Static_assert(sizeof(block) == 8, "tile header");
        if (receive(&block, 8))
            return -1;
        unsigned w = block.w, h = block.h;
        if (!w || !h || w > 32 || h > 16 || block.x + w > screen.width ||
            block.y + h > screen.height || (block.bytes != 2 && block.bytes != w * h * 2))
            return -1;
        uint16_t raw[512];
        if (receive(raw, block.bytes))
            return -1;
        for (unsigned j = 0; j < w * h; j++) {
            uint32_t c = raw[block.bytes == 2 ? 0 : j];
            uint32_t rgb = ((c & 0xf800) << 8) | ((c & 0x7e0) << 5) | ((c & 31) << 3);
            tile[j] = rgb | ((rgb >> 5) & 0x070007) | ((rgb >> 6) & 0x000300);
        }
        if (display(block.x, block.y, w, h))
            return 1;
    }
    return count && present() ? 1 : 0;
}
static int browse(void) {
    int rc = pair();
    if (rc)
        return rc;
    for (;;) {
        struct record {
            uint8_t type, buttons;
            int16_t value;
            uint16_t x, y;
        } events[BATCH];
        _Static_assert(sizeof(struct record) == 8, "wire input");
        uint8_t n = 0;
        altos_widget_event_t e;
        for (unsigned j = 0; j < BATCH; j++) {
            int ready = event(&e);
            if (ready == ALTOS_USER_EAGAIN || ready == 0)
                break;
            if (ready != 1)
                return 1;
            if (e.type < 1 || e.type > 3)
                continue;
            if (e.type == ALTOS_WIDGET_KEY)
                e.x = e.y = 0;
            else if ((unsigned)e.x >= screen.width || (unsigned)e.y >= screen.height)
                continue;
            if (e.type == ALTOS_WIDGET_POINTER && n && events[n - 1].type == 2 &&
                events[n - 1].buttons == (uint8_t)e.buttons)
                --n;
            events[n++] = (struct record){e.type, e.buttons, e.value, e.x, e.y};
        }
        if (send_bytes(&n, 1) || (n && send_bytes(events, 8u * n)))
            return -1;
        rc = frame();
        if (rc)
            return rc;
        if (!n && pause_tick())
            return 1;
    }
}

int main(void) {
    if (altos_user_call(ALTOS_USER_WIDGET_INFO, (uintptr_t)&screen, 0) < 0) {
        game = 1;
        screen = (altos_widget_info_t){160, 120, ALTOS_WIDGET_PIXEL_XRGB8888, 512};
    }
    if (screen.pixel_format != ALTOS_WIDGET_PIXEL_XRGB8888 || !screen.max_pixels ||
        screen.width < 160 || screen.height < 120)
        return 1;
    if (screen.width > 1920)
        screen.width = 1920;
    if (screen.height > 1200)
        screen.height = 1200;
    for (;;) {
        if (splash("CONNECTING", -1)) {
            static const char error[] =
                "Nihonium requires foreground widget or game canvas access.\n";
            altos_app_write(error, sizeof(error) - 1);
            return 1;
        }
        int rc = connect_host() ? -1 : browse();
        if (sock >= 0)
            altos_user_call(ALTOS_USER_TCP_CLOSE, sock, 0);
        if (rc > 0)
            break;
        if (splash(rc == -2 ? "PIN REJECTED" : "HOST OFFLINE", -2))
            return 1;
        int k;
        do {
            k = key();
        } while (k != 13 && k != 10 && k != 27);
        if (k == 27)
            break;
    }
    return 0;
}
