#ifndef NH_HTTP_H
#define NH_HTTP_H
#include "net/runtime.h"

constexpr unsigned URL_SIZE = 384;
inline unsigned len(const char *s) {
    unsigned i = 0;
    while (s[i])
        ++i;
    return i;
}
inline bool prefix(const char *a, const char *b) {
    for (; *b; ++a, ++b)
        if (blink::ToAsciiLower(*a) != blink::ToAsciiLower(*b))
            return false;
    return true;
}
inline bool same(const char *a, const char *b) { return prefix(a, b) && !a[len(b)]; }
template <unsigned N> bool copy(char (&dst)[N], const char *s) {
    unsigned i = 0;
    while (s[i] && i < N - 1) {
        dst[i] = s[i];
        ++i;
    }
    if (s[i]) {
        dst[0] = 0;
        return false;
    }
    dst[i] = 0;
    return true;
}
struct Buffer {
    char *p;
    unsigned cap, n = 0;
    bool append(const char *s, unsigned count) {
        if (count >= cap - n)
            return false;
        for (unsigned i = 0; i < count; ++i)
            p[n++] = s[i];
        p[n] = 0;
        return true;
    }
    bool add(const char *s) { return append(s, len(s)); }
};
struct Address {
    char host[254]{};
    char path[URL_SIZE + 1]{};
    int port = 80;
    unsigned authority_end = 0;
    bool parse(char *text) {
        unsigned n = len(text);
        if (n >= URL_SIZE || !prefix(text, "http://") || text[7] == '/')
            return false;
        for (unsigned i = 0; i < n; i++)
            if (text[i] <= 32 || text[i] >= 127 || text[i] == '\\')
                return false;
        View<char> spec(text, n);
        auto p = url::ParseStandardUrl(spec);
        if (p.username.is_valid() || p.password.is_valid() || p.host.is_empty() ||
            p.host.begin != 7 || p.host.len > 253 || p.port.len == 0)
            return false;
        int part = 0;
        for (int i = 0; i < p.host.len; ++i) {
            char c = text[p.host.begin + i];
            if (c == '.') {
                if (!part || host[i - 1] == '-')
                    return false;
                part = 0;
            } else if ((!blink::IsAsciiAlphanumeric(c) && (c != '-' || !part)) || ++part > 63)
                return false;
            host[i] = c;
        }
        if (!part || host[p.host.len - 1] == '-')
            return false;
        if (p.port.is_valid())
            port = url::ParsePort(spec, p.port);
        if (port <= 0)
            return false;
        authority_end = p.port.is_valid() ? p.port.end() : p.host.end();
        unsigned end = p.ref.is_valid() ? p.ref.begin - 1 : n;
        if (end < authority_end)
            return false;
        Buffer dst{path, sizeof(path)};
        return (text[authority_end] == '/' || dst.add("/")) &&
               dst.append(text + authority_end, end - authority_end);
    }
};

inline bool resolve_link(char *base, const char *link, char (&out)[URL_SIZE]) {
    if (!*link || *link == '#')
        return false;
    if (prefix(link, "http://") || prefix(link, "https://"))
        return copy(out, link);
    if (prefix(base, "nihonium://"))
        return prefix(link, "nihonium://") && copy(out, link);
    Address a;
    if (!a.parse(base))
        return false;
    Buffer dst{out, URL_SIZE};
    if (prefix(link, "//"))
        return dst.add("http:") && dst.add(link);
    if (!dst.append(base, a.authority_end))
        return false;
    if (*link != '/') {
        for (unsigned i = 0; link[i] && link[i] != '/' && link[i] != '?' && link[i] != '#'; ++i)
            if (link[i] == ':')
                return false;
        unsigned cut = 0;
        while (a.path[cut] && a.path[cut] != '?')
            ++cut;
        if (*link != '?') {
            while (cut && a.path[cut - 1] != '/')
                --cut;
            while (prefix(link, "../") || prefix(link, "./")) {
                if (link[1] == '.') {
                    if (cut > 1) {
                        --cut;
                        while (cut > 1 && a.path[cut - 1] != '/')
                            --cut;
                    }
                    link += 3;
                } else
                    link += 2;
            }
        }
        if (!dst.append(a.path, cut))
            return false;
    }
    return dst.add(link);
}

inline bool ipv4(const char *host, uint32_t &ip) {
    ip = 0;
    for (unsigned i = 0; i < 4; ++i) {
        unsigned count = 0, octet = 0;
        while (*host >= '0' && *host <= '9') {
            if (++count > 3)
                return false;
            octet = octet * 10 + *host++ - '0';
        }
        if (!count || octet > 255)
            return false;
        ip = (ip << 8) | octet;
        if (i < 3 && *host++ != '.')
            return false;
    }
    return *host == 0;
}
struct Source {
    static constexpr unsigned max = 32768;
    char bytes[max + 1];
    unsigned length;
    char location[URL_SIZE];
    bool plain;
    int status;
};
static Source source;
static char head[8193];

inline bool media_type(const char *value, const char *name) {
    if (!prefix(value, name))
        return false;
    value += len(name);
    while (*value == ' ' || *value == '\t')
        ++value;
    return !*value || *value == ';';
}

struct Headers {
    int expected = -1;
    bool chunked = false;
    const char *parse(unsigned bytes) {
        for (unsigned i = 0; i < bytes; i++)
            if (!head[i])
                return "Invalid header";
        if (bytes < 16 || (!prefix(head, "HTTP/1.1 ") && !prefix(head, "HTTP/1.0 ")))
            return "Invalid HTTP";
        source.status = 0;
        for (int i = 9; i < 12; ++i) {
            if (head[i] < '0' || head[i] > '9')
                return "Invalid HTTP status";
            source.status = source.status * 10 + head[i] - '0';
        }
        unsigned i = 0;
        while (i + 1 < bytes) {
            unsigned start = i;
            while (i + 1 < bytes && !(head[i] == '\r' && head[i + 1] == '\n'))
                ++i;
            if (i + 1 >= bytes)
                return "Invalid HTTP header";
            head[i] = 0;
            i += 2;
            if (!start)
                continue;
            char *field = head + start;
            if (!*field)
                break;
            char *value = field;
            while (*value && *value != ':')
                ++value;
            if (!*value)
                return "Invalid HTTP header";
            *value++ = 0;
            while (*value == ' ' || *value == '\t')
                ++value;
            unsigned m = len(value);
            while (m && (value[m - 1] == ' ' || value[m - 1] == '\t'))
                value[--m] = 0;
            if (same(field, "Transfer-Encoding")) {
                if (chunked || !same(value, "chunked"))
                    return "Unsupported transfer coding";
                chunked = true;
            } else if (same(field, "Content-Length")) {
                if (expected != -1 || !*value)
                    return "Invalid length";
                expected = 0;
                for (; *value; value++) {
                    if (*value < '0' || *value > '9')
                        return "Invalid length";
                    expected = expected * 10 + *value - '0';
                    if (expected > int(Source::max))
                        return "Page exceeds 32 KiB";
                }
            } else if (same(field, "Content-Encoding") && !same(value, "identity"))
                return "Compressed response";
            else if (same(field, "Location")) {
                if (!copy(source.location, value))
                    return "Long redirect";
            } else if (same(field, "Content-Type")) {
                source.plain = media_type(value, "text/plain");
                if (!source.plain && !media_type(value, "text/html") &&
                    !media_type(value, "application/xhtml+xml"))
                    return "Unsupported content type";
            }
        }
        if (chunked && expected >= 0)
            return "Conflicting HTTP framing";
        return nullptr;
    }
};

static const char *receive_http(int fd) {
    Headers headers;
    unsigned count = 0;
    bool body = false;
    source.length = 0;
    source.location[0] = 0;
    source.plain = false;
    // One decoder per response. Feed short segments, never the entire document.
    net::HttpChunkedDecoder decoder;
    char block[1200];
    for (;;) {
        int nr = tcp_read(fd, block, sizeof(block));
        if (nr < 0)
            return "応答を受信できません";
        if (!nr) {
            if (!body || (headers.chunked && !decoder.reached_eof()) ||
                (headers.expected >= 0 && int(source.length) != headers.expected))
                return "Incomplete response";
            break;
        }
        int i = 0;
        while (!body && i < nr) {
            if (count == sizeof(head) - 1)
                return "Headers exceed 8 KiB";
            head[count++] = block[i++];
            if (count >= 4 && head[count - 4] == '\r' && head[count - 3] == '\n' &&
                head[count - 2] == '\r' && head[count - 1] == '\n') {
                head[count] = 0;
                if (auto *error = headers.parse(count))
                    return error;
                body = true;
            }
        }
        if (!body)
            continue;
        int take = nr - i;
        if (headers.chunked) {
            take = decoder.FilterBuf(
                {reinterpret_cast<uint8_t *>(block + i), static_cast<size_t>(take)});
            if (take < 0 || decoder.bytes_after_eof())
                return "Bad HTTP chunks";
        }
        if (source.length + take > Source::max)
            return "Page exceeds 32 KiB";
        for (int j = 0; j < take; j++)
            source.bytes[source.length++] = block[i + j];
        if (decoder.reached_eof() || headers.expected == int(source.length))
            break;
        if (headers.expected >= 0 && int(source.length) > headers.expected)
            return "Incorrect length";
    }
    source.bytes[source.length] = 0;
    return nullptr;
}
static const char *request(char *url_text) {
    Address a;
    if (prefix(url_text, "https:"))
        return "HTTPS は未対応です";
    if (!a.parse(url_text))
        return "http:// から入力してください";
    uint32_t ip;
    if (!ipv4(a.host, ip) && dns(a.host, len(a.host), &ip) < 0)
        return "名前を解決できません";
    char text[1024];
    Buffer request{text, sizeof(text)};
    if (!request.add("GET ") || !request.add(a.path) || !request.add(" HTTP/1.1\r\nHost: ") ||
        !request.append(url_text + 7, a.authority_end - 7) ||
        !request.add("\r\nAccept: text/html, text/plain\r\nAccept-Encoding: "
                     "identity\r\nUser-Agent: Nihonium-ALTOS/0.1\r\nConnection: close\r\n\r\n"))
        return "URL too long";
    int fd = tcp_open(ip, a.port);
    if (fd < 0)
        return "接続できません";
    auto *error = tcp_write(fd, text, request.n) < 0 ? "送信できません" : receive_http(fd);
    tcp_close(fd);
    return error;
}
#endif
