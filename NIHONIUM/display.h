#ifndef NH_DISPLAY_H
#define NH_DISPLAY_H
struct Glyph {
    uint16_t code;
    uint8_t rows[8];
};
static constexpr Glyph font[] = {
#include "misaki.inc"
};
static const uint8_t *bitmap(uint16_t code) {
    int lo = 0, hi = int(sizeof(font) / sizeof(font[0]));
    while (lo < hi) {
        int m = (lo + hi) / 2;
        if (code == font[m].code)
            return font[m].rows;
        if (code < font[m].code)
            hi = m;
        else
            lo = m + 1;
    }
    static const uint8_t missing[8] = {0xfe, 0x82, 0x82, 0x82, 0x82, 0x82, 0xfe, 0};
    return missing;
}
constexpr uint32_t ink = 0x182941, accent = 0xe95434, white = 0xffffff, soft = 0xe9eef4,
                   muted = 0x566780;
static int width, height, z, band, height_band, rows, toolbar, footer;
static uint32_t *strip;
static bool use_frame;
static int smaller(int a, int b) { return a < b ? a : b; }
static int larger(int a, int b) { return a > b ? a : b; }
static void box(int x, int y, int w, int h, uint32_t color) {
    if (y >= band + height_band || y + h <= band)
        return;
    int left = larger(0, x), right = smaller(width, x + w);
    for (int j = larger(y, band); j < smaller(y + h, band + height_band); j++)
        for (int i = left; i < right; i++)
            strip[(j - band) * width + i] = color;
}
static void glyph(int x, int y, uint16_t ch, int scale, uint32_t color) {
    if (y >= band + height_band || y + 8 * scale <= band || ch == ' ')
        return;
    auto bits = bitmap(ch);
    for (int j = 0; j < 8; j++)
        for (int i = 0; i < 8; i++)
            if (bits[j] & (128 >> i))
                box(x + i * scale, y + j * scale, scale, scale, color);
}
static void label(int x, int y, const char *text, int scale, uint32_t color, int right = 1920) {
    if (y >= band + height_band || y + 8 * scale <= band)
        return;
    blink::SegmentedString s(text, len(text));
    while (s.pos < s.size) {
        auto c = s.CurrentChar();
        int next = x + int(advance(c)) * scale;
        if (next > right)
            return;
        glyph(x, y, c, scale, color);
        x = next;
        s.AdvancePastNonNewline();
    }
}
static uint32_t mix(uint32_t a, uint32_t b, int n) {
    n = smaller(256, larger(0, n));
    uint32_t r = 0;
    for (int shift = 0; shift < 24; shift += 8)
        r |= ((((a >> shift) & 255) * (256 - n) + ((b >> shift) & 255) * n) >> 8) << shift;
    return r;
}
static int magnitude(int v) { return v < 0 ? -v : v; }
static void landscape() {
    int h = height - toolbar - footer;
    int r = smaller(width / 14, h / 8);
    for (int j = 0; j < height_band; ++j) {
        int y = band + j - toolbar;
        if (y < 0 || y >= h)
            continue;
        auto sky = mix(0xfff3e1, 0xffc294, y * 230 / h);
        auto lake = mix(0xe7a384, 0x865f75, (y - h * 3 / 4) * 870 / h);
        for (int x = 0; x < width; ++x) {
            int xx = x * 1000 / width, yy = y * 1000 / h;
            int dx = x - width * 83 / 100, dy = y - h * 51 / 100;
            auto color = sky;
            if (dx * dx + dy * dy < r * r)
                color = 0xf5603e;
            int d = magnitude(xx - 180), slope = 455 + d * 330 / (d + 135);
            int jitter = (xx * 53 % 113) / 14 + (xx / 21 * 17 % 11);
            if (yy > slope + jitter)
                color = yy < 533 + ((xx * 7) % 59) ? 0xfff2de : 0xb4797c;
            int edge = smaller(xx, 1000 - xx);
            int ridge = yy - jitter;
            if (ridge > 545 + edge / 3 + magnitude(xx % 123 - 61) / 2)
                color = 0x8c6375;
            if (ridge > 600 + edge / 3 + magnitude(xx % 141 - 70) / 2)
                color = 0x57516b;
            if (yy > 750)
                color = (xx + yy * 7) % 89 < 23 ? mix(lake, white, 45) : lake;
            if (yy > 682 + edge / 2 + jitter * 2)
                color = 0x303853;
            if (yy > 751 + edge / 2 + jitter - magnitude(xx % 15 - 7) * 5)
                color = ink;
            strip[j * width + x] = color;
        }
    }
}
static void logo(int x, int y, int s) {
    box(x, y, 2 * s, 9 * s, accent);
    box(x + 7 * s, y, 2 * s, 9 * s, accent);
    for (int j = 0; j < 9; j++)
        box(x + (j * 7 / 8) * s, y + j * s, 2 * s, s, 0xfc603f);
}
#endif
