/* Small resident bitmap font so disconnects and pairing need no renderer. */
static const unsigned char glyph[26][5] = {
    {126, 9, 9, 9, 126},   {127, 73, 73, 73, 54}, {62, 65, 65, 65, 34},   {127, 65, 65, 34, 28},
    {127, 73, 73, 73, 65}, {127, 9, 9, 9, 1},     {62, 65, 73, 73, 122},  {127, 8, 8, 8, 127},
    {65, 65, 127, 65, 65}, {32, 64, 65, 63, 1},   {127, 8, 20, 34, 65},   {127, 64, 64, 64, 64},
    {127, 2, 12, 2, 127},  {127, 4, 8, 16, 127},  {62, 65, 65, 65, 62},   {127, 9, 9, 9, 6},
    {62, 65, 81, 33, 94},  {127, 9, 25, 41, 70},  {70, 73, 73, 73, 49},   {1, 1, 127, 1, 1},
    {63, 64, 64, 64, 63},  {31, 32, 64, 32, 31},  {127, 32, 24, 32, 127}, {99, 20, 8, 20, 99},
    {3, 4, 120, 4, 3},     {97, 81, 73, 69, 67}};
static int lettering(int x, int y, int scale, const char *s) {
    if (y < 0 || y >= 7 * scale)
        return 0;
    int n = 0;
    while (s[n])
        ++n;
    x += 3 * n * scale;
    if (x < 0 || x >= n * 6 * scale)
        return 0;
    x /= scale;
    y /= scale;
    int i = s[x / 6] - 'A';
    return i >= 0 && i < 26 && x % 6 < 5 && (glyph[i][x % 6] & (1 << y));
}
static uint32_t splash_pixel(int x, int y, int z, const char *msg, int dots) {
    if (lettering(x, y + 23 * z, 2 * z, "NIHONIUM"))
        return 0x17273f;
    if (lettering(x, y + 2 * z, z, msg))
        return 0x485c74;
    if (lettering(x, y - 36 * z, z, dots == -2 ? "ENTER RETRY    ESC EXIT" : "ESC EXIT"))
        return 0x637485;
    if (y >= -42 * z && y < -31 * z && x >= -6 * z && x < 6 * z) {
        int u = x / z, v = (y + 42 * z) / z;
        if (u <= -4 || u >= 3 || (v - u >= 3 && v - u <= 7))
            return 0xed5136;
    }
    if (dots >= 0 && y >= 14 * z && y < 20 * z && x >= -36 * z && x < 36 * z) {
        int off = (x + 36 * z) / z;
        if (off % 12 >= 3 && off % 12 < 9)
            return off / 12 < dots ? 0xed5136 : 0xc4cfda;
    }
    return 0xfff9ef;
}
