#ifndef NIHONIUM_NET_RUNTIME_H
#define NIHONIUM_NET_RUNTIME_H
#include "stddef.h"

static size_t min_size(size_t a, size_t b) { return a < b ? a : b; }
template <class T> struct View {
    T *p;
    size_t n;
    static constexpr size_t npos = static_cast<size_t>(-1);
    View(T *data, size_t size) : p(data), n(size) {}
    template <class U> View(const View<U> &x) : p(x.p), n(x.n) {}
    T operator[](size_t i) const {
        CHECK(i < n);
        return p[i];
    }
    T back() const { return (*this)[n - 1]; }
    size_t size() const { return n; }
    size_t length() const { return n; }
    bool empty() const { return !n; }
    View substr(size_t i, size_t len) const {
        CHECK(i <= n);
        return {p + i, min_size(n - i, len)};
    }
    View first(size_t len) const { return substr(0, len); }
    View subspan(size_t i) const { return substr(i, n); }
    size_t find_first_of(T c, size_t start) const {
        for (size_t i = start; i < n; ++i)
            if (p[i] == c)
                return i;
        return npos;
    }
    size_t find(T c) const { return find_first_of(c, 0); }
    void copy_prefix_from(View<const uint8_t> tail) {
        // The decoder always compacts a suffix towards the front.
        CHECK(tail.n <= n);
        for (size_t i = 0; i < tail.n; i++)
            p[i] = tail.p[i];
    }
};
namespace url {
struct Offsets {
    size_t first, second;
};
enum class ParserMode { kSpecialURL, kNonSpecialURL };
struct Component {
    int begin, len;
    Component(int b = 0, int n = -1) : begin(b), len(n) {}
    static Component Create(size_t b, size_t n) { return {int(b), int(n)}; }
    int end() const { return begin + len; }
    void reset() {
        begin = 0;
        len = -1;
    }
    bool is_valid() const { return len >= 0; }
    bool is_empty() const { return len <= 0; }
    size_t CheckedEnd() const {
        CHECK(is_valid());
        return end();
    }
};
struct Parsed {
    Component scheme, username, password, host, port, path, query, ref;
};
constexpr int PORT_UNSPECIFIED = -1, PORT_INVALID = -2;
inline int decimal_port(const char *p) {
    int d = 0;
    while (*p)
        d = d * 10 + (*p++ - '0');
    return d;
}
} // namespace url
#include "url_parse.inc"

namespace net {
constexpr int ERR_INVALID_CHUNKED_ENCODING = -321;
struct LineBuffer {
    uint8_t bytes[16384];
    unsigned used = 0;
    size_t length() const { return used; }
    size_t size() const { return used; }
    bool empty() const { return !used; }
    void clear() { used = 0; }
    void append(View<const uint8_t> src) {
        CHECK(used + src.n <= sizeof(bytes));
        for (size_t i = 0; i < src.n; ++i)
            bytes[used++] = src.p[i];
    }
    View<const uint8_t> view() const { return {bytes, used}; }
};
inline unsigned hex_digit(uint8_t c) {
    if (c >= '0' && c <= '9')
        return c - '0';
    c |= 32;
    return c >= 'a' && c <= 'f' ? c - 'a' + 10 : 16;
}
inline bool only_hex_digits(View<const uint8_t> s) {
    if (!s.n)
        return false;
    for (size_t i = 0; i < s.n; ++i)
        if (hex_digit(s[i]) >= 16)
            return false;
    return true;
}
inline bool hex_to_int64(View<const uint8_t> s, int64_t *v) {
    uint64_t n = 0;
    for (size_t i = 0; i < s.n; ++i) {
        if (n > 0x07ffffffffffffffULL)
            return false;
        n = n * 16 + hex_digit(s[i]);
    }
    *v = static_cast<int64_t>(n);
    return true;
}
} // namespace net
#include "http_chunked_decoder.inc"
#endif
