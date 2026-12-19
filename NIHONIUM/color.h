#ifndef NH_COLOR_H
#define NH_COLOR_H

namespace blink {
struct Color {
    uint32_t argb;
    static Color FromRGBA32(uint32_t value) { return {value}; }
    uint32_t over_white() const {
        unsigned alpha = argb >> 24;
        uint32_t rgb = 0;
        for (unsigned shift = 0; shift < 24; shift += 8) {
            unsigned channel = (argb >> shift) & 255;
            unsigned mixed = (channel * alpha + 255 * (255 - alpha) + 127) / 255;
            rgb |= mixed << shift;
        }
        return rgb;
    }
};
#include "blink/hex_color.inc"
} // namespace blink

// A deliberately small set of inline text styles. Blink performs hex parsing.
// Only colors and their indexes survive into the foreground document.
struct TextColors {
    uint32_t rgb[32];
    unsigned count;
    void reset() {
        count = 2;
        rgb[0] = 0x182941;
        rgb[1] = 0xc93b29;
    }
    unsigned index(uint32_t value, unsigned fallback) {
        for (unsigned i = 0; i < count; ++i)
            if (rgb[i] == value)
                return i;
        if (count == 32)
            return fallback;
        rgb[count] = value;
        return count++;
    }
    unsigned inline_color(const char *css, unsigned inherited) {
        while (*css) {
            const char *end = css;
            while (*end && *end != ';')
                ++end;
            const char *value = css;
            css = *end ? end + 1 : end;
            while (value < end && *value <= ' ')
                ++value;
            if (end - value < 6 || !prefix(value, "color"))
                continue;
            value += 5;
            while (value < end && *value <= ' ')
                ++value;
            if (value == end || *value++ != ':')
                continue;
            while (value < end && *value <= ' ')
                ++value;
            if (value == end || *value++ != '#')
                continue;
            while (end > value && end[-1] <= ' ')
                --end;
            blink::Color color;
            if (blink::ParseHexColorInternal(View<const char>(value, end - value), color))
                inherited = index(color.over_white(), inherited);
        }
        return inherited;
    }
};
struct TextStyle {
    struct Parent {
        unsigned tag, color;
    };
    Parent stack[24];
    unsigned depth = 0, ignored = 0, color = 0;
    void update(const blink::HTMLToken &tok, bool open, bool heading, TextColors &colors) {
        const char *names[] = {"span",   "div", "p", "pre",     "li",      "b",
                               "strong", "em",  "i", "section", "article", "a"};
        unsigned tag = 0;
        if (heading)
            tag = 100 + tok.name.chars[1] - '0';
        else
            for (unsigned i = 0; i < sizeof(names) / sizeof(*names); i++)
                if (tok.name.is(names[i])) {
                    tag = i + 1;
                    break;
                }
        if (!tag)
            return;
        if (open) {
            if (depth == 24) {
                ++ignored;
                return;
            }
            stack[depth++] = {tag, color};
            if (heading && color == 0)
                color = 1;
            if (!tok.bad_style)
                color = colors.inline_color(tok.style, color);
        } else if (ignored)
            --ignored;
        else {
            for (unsigned i = depth; i > 0; --i)
                if (stack[i - 1].tag == tag) {
                    depth = i - 1;
                    color = stack[depth].color;
                    break;
                }
        }
    }
};
#endif
