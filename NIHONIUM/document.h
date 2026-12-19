#ifndef NH_DOCUMENT_H
#define NH_DOCUMENT_H
#include "color.h"
// Layout for the limited text view. HTML tokenization itself runs in Blink.
static unsigned advance(uint16_t c) { return c < 128 ? 5 : 9; }
struct Document {
    struct Cell {
        uint16_t ch;
        uint8_t link, style;
    };
#ifdef NH_TLS
    static constexpr int capacity = 4096, limit = 512, link_limit = 16;
#else
    static constexpr int capacity = 19000, limit = 1536, link_limit = 32;
#endif
    TextColors colors;
    Cell cells[capacity];
    uint16_t start[limit + 1];
    char href[link_limit][URL_SIZE];
    int links, used, lines, columns, width, selected, scroll;
    bool clipped;
    void reset(int cols) {
        colors.reset();
        columns = cols;
        links = used = width = scroll = selected = 0;
        lines = 1;
        start[0] = 0;
        clipped = false;
    }
    void newline(bool force = false) {
        if (!width && !force)
            return;
        if (lines == limit) {
            clipped = true;
            return;
        }
        start[lines++] = used;
        width = 0;
    }
    void emit(uint16_t c, int link, unsigned style) {
        if (clipped)
            return;
        if (width + int(advance(c)) > columns)
            newline();
        if (clipped || used == capacity) {
            clipped = true;
            return;
        }
        if (!width && c == ' ')
            return;
        cells[used++] = {c, static_cast<uint8_t>(link), static_cast<uint8_t>(style)};
        width += advance(c);
    }
    int link_at(int line, int x) const {
        if (line < 0 || line >= lines || x < 0)
            return 0;
        for (int i = start[line]; i < start[line + 1]; ++i) {
            x -= advance(cells[i].ch);
            if (x < 0)
                return cells[i].link;
        }
        return 0;
    }
    void select_next(int rows) {
        if (!links)
            return;
        selected = selected % links + 1;
        for (int i = 0; i < lines; ++i) {
            for (int j = start[i]; j < start[i + 1]; ++j)
                if (cells[j].link == selected) {
                    if (i < scroll || i >= scroll + rows)
                        scroll = i;
                    return;
                }
        }
    }
    void parse(char *base, const char *html, unsigned n, bool plain) {
        using Tok = blink::HTMLToken;
        blink::exceeded = false;
        blink::SegmentedString src(html, n);
        blink::HTMLTokenizer tokenizer(blink::HTMLParserOptions{});
        if (plain)
            tokenizer.SetState(blink::HTMLTokenizer::kPLAINTEXTState);
        int anchor = 0;
        TextStyle style;
        bool pre = plain, space = false, head_section = false;
        blink::Name hidden;
        unsigned budget = 2 * n + 16;
        while (!clipped && budget) {
            --budget;
            auto *tok = tokenizer.NextToken(src);
            if (!tok || tok->GetType() == Tok::kEOF)
                break;
            if (blink::exceeded) {
                clipped = true;
                break;
            }
            auto type = tok->GetType();
            if (type == Tok::kStartTag || type == Tok::kEndTag) {
                const auto &t = tok->GetName();
                const bool open = type == Tok::kStartTag;
                if (open)
                    tokenizer.UpdateStateFor(*tok);
                if (!hidden.IsEmpty()) {
                    if (!open && hidden == t)
                        hidden.clear();
                } else if (t.is("head"))
                    head_section = open;
                else if (t.is("body"))
                    head_section = false;
                else if (open &&
                         (t.is("script") || t.is("style") || t.is("title") || t.is("iframe") ||
                          t.is("noembed") || t.is("noframes") || t.is("template")))
                    hidden = t;
                else if (!head_section) {
                    if (t.is("a")) {
                        anchor = 0;
                        if (open && !tok->bad_href && links < link_limit &&
                            resolve_link(base, tok->href, href[links]))
                            anchor = ++links;
                    }
                    if (t.is("pre"))
                        pre = open;
                    bool h = t.size() == 2 && t.chars[0] == 'h' && t.chars[1] >= '1' &&
                             t.chars[1] <= '6';
                    style.update(*tok, open, h, colors);
                    if (h || t.is("p") || t.is("section") || t.is("br") || t.is("li") ||
                        t.is("div") || t.is("tr") || t.is("article") || t.is("hr") || t.is("pre")) {
                        newline(t.is("br"));
                        space = false;
                    }
                    if (open && t.is("li")) {
                        emit(0x30fb, 0, style.color);
                    }
                }
            } else if (type == Tok::kCharacter && !head_section && hidden.IsEmpty()) {
                for (unsigned i = 0; i < tok->length; ++i) {
                    uint16_t c = workspace.input.parsing.chars[i];
                    if (pre && c == '\n') {
                        newline(true);
                        continue;
                    }
                    if (c <= 32) {
                        if (pre)
                            emit(' ', anchor, style.color);
                        else
                            space = true;
                        continue;
                    }
                    if (space && width)
                        emit(' ', 0, style.color);
                    space = false;
                    emit(c, anchor, style.color);
                }
            }
            tokenizer.ClearToken();
        }
        if (!budget)
            clipped = true;
        start[lines] = used;
    }
};
static Document doc;
#endif
