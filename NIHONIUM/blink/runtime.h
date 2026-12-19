#ifndef NIHONIUM_BLINK_RUNTIME_H
#define NIHONIUM_BLINK_RUNTIME_H
#include <stddef.h>

// The App Engine ABI has no hosted C++ library. Keep tokenizer state local,
// with a single bounded character buffer shared by the foreground document.
#define DCHECK_IS_ON() 0
#define DCHECK(x) ((void)sizeof(bool(x)))
#define DCHECK_EQ(a, b) DCHECK((a) == (b))
#define DCHECK_NE(a, b) DCHECK((a) != (b))
#define NOTREACHED() __builtin_trap()
#define CHECK(x)                                                                                   \
    do {                                                                                           \
        if (!(x))                                                                                  \
            NOTREACHED();                                                                          \
    } while (false)
#define CORE_EXPORT
#define DISALLOW_NEW()
#define USING_FAST_MALLOC(x)
#define ALWAYS_INLINE inline
#define NOINLINE __attribute__((noinline))

namespace blink {
using UChar = uint16_t;
using LChar = uint8_t;
using wtf_size_t = unsigned;
struct NoState {};
template <class T> struct Optional {
    T value{};
    bool present;
    Optional(NoState) : present(false) {}
    Optional(T v) : value(v), present(true) {}
    explicit operator bool() const { return present; }
    T operator*() const { return value; }
};
constexpr bool IsAscii(UChar c) { return c < 128; }
constexpr bool IsAsciiAlpha(UChar c) { return (c | 32) >= 'a' && (c | 32) <= 'z'; }
constexpr bool IsAsciiAlphanumeric(UChar c) { return IsAsciiAlpha(c) || (c >= '0' && c <= '9'); }
constexpr UChar ToAsciiLower(UChar c) { return IsAsciiAlpha(c) ? (c | 32) : c; }

// A contiguous UTF-8 source with one virtual EOF marker, never a stream of
// host-supplied tokens. Invalid sequences and non-BMP glyphs use U+FFFD.
struct SegmentedString {
    const uint8_t *bytes;
    size_t size, pos = 0;
    SegmentedString(const char *s, size_t n)
        : bytes(reinterpret_cast<const uint8_t *>(s)), size(n) {}
    bool IsClosed() const { return true; }
    bool IsEmpty() const { return pos > size; }
    size_t length() const { return IsEmpty() ? 0 : 1 + size - pos; }
    size_t NumberOfCharactersConsumed() const { return pos; }
    UChar decode(size_t &stride) const {
        stride = 1;
        if (pos >= size)
            return 0;
        unsigned b = bytes[pos];
        if (b < 128)
            return b;
        unsigned n = b < 194 ? 0 : b < 224 ? 2 : b < 240 ? 3 : b < 245 ? 4 : 0;
        if (!n || n > size - pos)
            return 0xfffd;
        uint32_t value = b & (127u >> n);
        for (unsigned i = 1; i < n; ++i) {
            uint8_t x = bytes[pos + i];
            if ((x & 192) != 128)
                return 0xfffd;
            value = value * 64 + (x & 63);
        }
        stride = n;
        if ((n == 3 && value < 2048) || n == 4 || (value >= 0xd800 && value <= 0xdfff))
            return 0xfffd;
        return static_cast<UChar>(value);
    }
    UChar CurrentChar() const {
        size_t stride;
        return decode(stride);
    }
    UChar AdvancePastNonNewline() {
        if (!IsEmpty()) {
            size_t stride;
            decode(stride);
            pos += stride;
        }
        return CurrentChar();
    }
    UChar AdvanceAndUpdateLineNumber() { return AdvancePastNonNewline(); }
    UChar AdvancePastNewlineAndUpdateLineNumber() { return AdvancePastNonNewline(); }
    enum LookAheadResult { kDidMatch, kDidNotMatch, kNotEnoughCharacters };
    LookAheadResult match(const char *s, bool fold) const {
        for (size_t i = 0; s[i]; i++) {
            if (pos + i >= size)
                return kNotEnoughCharacters;
            UChar c = bytes[pos + i];
            if ((fold ? ToAsciiLower(c) : c) != static_cast<unsigned char>(s[i]))
                return kDidNotMatch;
        }
        return kDidMatch;
    }
    LookAheadResult LookAhead(const char *s) const { return match(s, false); }
    LookAheadResult LookAheadIgnoringCase(const char *s) const { return match(s, true); }
    void Push(UChar c) {
        CHECK(pos > 0 && pos <= size && bytes[pos - 1] == c);
        --pos;
    }
    void AdvanceExpecting(UChar c) {
        if (c == CurrentChar())
            AdvancePastNonNewline();
    }
    void AdvanceExpecting(const char *s) {
        while (*s++ && pos < size)
            ++pos;
    }
    void AdvanceExpectingIgnoringAsciiCase(const char *s) { AdvanceExpecting(s); }
};

using UChar32 = int;
struct DecodedHTMLEntity {
    UChar data[2]{};
    unsigned length = 0;
    bool IsEmpty() const { return !length; }
    void Append(UChar32 cp) {
        CHECK(length < 2);
        data[length++] = cp > 65535 ? 0xfffd : cp;
    }
};
#include "html_entities.inc"

struct String {
    const char *text;
    const char *Impl() const { return text; }
    unsigned length() const {
        unsigned n = 0;
        while (text[n])
            n++;
        return n;
    }
};
inline bool EqualIgnoringAsciiCase(String a, const char *b) {
    unsigned i = 0;
    for (; a.text[i] && b[i]; ++i)
        if (ToAsciiLower(a.text[i]) != ToAsciiLower(b[i]))
            return false;
    return !a.text[i] && !b[i];
}
static bool exceeded;
template <class T, unsigned N> struct LiteralBufferBase {
    // Both tag-name buffers have the same type to avoid lossy conversions.
    char chars[128]{};
    unsigned used = 0;
    const char *begin() const { return chars; }
    const char *end() const { return chars + used; }
    String AsString() const { return {chars}; }
    unsigned size() const { return used; }
    bool IsEmpty() const { return !used; }
    void clear() {
        used = 0;
        chars[0] = 0;
    }
    void AddChar(UChar c) {
        if (used + 1 >= sizeof(chars)) {
            exceeded = true;
            return;
        }
        chars[used++] = c > 127 ? '?' : char(c);
        chars[used] = 0;
    }
    bool is(const char *text) const {
        for (unsigned i = 0; i < used; i++)
            if (!text[i] || chars[i] != text[i])
                return false;
        return !text[used];
    }
    bool operator==(const LiteralBufferBase &other) const { return is(other.chars); }
};
template <unsigned N> using UCharLiteralBuffer = LiteralBufferBase<char, N>;
template <unsigned N> using LCharLiteralBuffer = LiteralBufferBase<char, N>;
template <class T, unsigned N> bool Equal(const char *s, const LiteralBufferBase<T, N> &b) {
    return b.is(s);
}

namespace html_names {
enum class HTMLTag {
    kTextarea,
    kTitle,
    kPlaintext,
    kScript,
    kStyle,
    kIFrame,
    kXmp,
    kNoembed,
    kNoframes,
    kNoscript,
    kOther
};
struct ScriptTag {
    String LocalName() const { return {"script"}; }
};
constexpr ScriptTag kScriptTag{};
} // namespace html_names
namespace html_tokenizer_names {
constexpr auto kCdata = "[CDATA[", kDashDash = "--", kDoctype = "doctype", kPublic = "public",
               kSystem = "system";
}
using Name = UCharLiteralBuffer<32>;
inline html_names::HTMLTag LookupHtmlTag(const Name &name) {
    const char *tags[] = {"textarea", "title", "plaintext", "script",   "style",
                          "iframe",   "xmp",   "noembed",   "noframes", "noscript"};
    for (unsigned i = 0; i < 10; i++)
        if (name.is(tags[i]))
            return static_cast<html_names::HTMLTag>(i);
    return html_names::HTMLTag::kOther;
}

struct HTMLParserOptions {
    static constexpr bool scripting_flag = false, track_attributes_ranges = false;
};
struct RuntimeEnabledFeatures {
    static constexpr bool CSSHexAlphaColorEnabled() { return true; }
    static constexpr bool HTMLParserTruncatedMarkupDeclarationEnabled() { return true; }
    static constexpr bool HTMLProcessingInstructionEnabled() { return false; }
};
// Attribute source offsets are disabled. Only the first href and style are retained.
struct HTMLAttributesRanges {
    void AddAttribute(size_t) {}
    void BeginAttributeValue(size_t) {}
    void EndAttributeName(size_t) {}
    void EndAttributeValue(size_t) {}
};

struct HTMLToken {
    using DataVector = Name;
    enum Kind { kUninitialized, kCharacter, kStartTag, kEndTag, kEOF, kDoctype, kComment };
    Kind type = kUninitialized;
    Name name, attribute;
    unsigned length = 0, href_len = 0;
    bool seen_href = false, skip_href = false, bad_href = false;
    char href[384]{};
    char style[192]{};
    unsigned style_len = 0;
    bool seen_style = false, bad_style = false;
    void Clear() {
        type = kUninitialized;
        name.clear();
        attribute.clear();
        length = href_len = 0;
        seen_href = skip_href = bad_href = false;
        href[0] = 0;
        style[0] = 0;
        style_len = 0;
        seen_style = bad_style = false;
    }
    const Name &GetName() const { return name; }
    Kind GetType() const { return type; }
    void MakeEndOfFile() { type = kEOF; }
    void EnsureIsCharacterToken() { type = kCharacter; }
    void AppendToCharacter(UChar c) {
        auto &chars = workspace.input.parsing.chars;
        if (length < sizeof(chars) / sizeof(*chars))
            workspace.input.parsing.chars[length++] = c;
        else
            exceeded = true;
    }
    void AppendToCharacter(const Name &s) {
        for (auto c : s)
            AppendToCharacter(c);
    }
    void BeginStartTag(UChar c) {
        type = kStartTag;
        name.AddChar(c);
    }
    void BeginEndTag(UChar c) {
        type = kEndTag;
        name.AddChar(c);
    }
    void BeginEndTag(const Name &n) {
        type = kEndTag;
        name = n;
    }
    void AppendToName(UChar c) { name.AddChar(c); }
    void AddNewAttribute(UChar c) {
        if (attribute.is("href"))
            seen_href = true;
        skip_href = seen_href;
        if (attribute.is("style"))
            seen_style = true;
        attribute.clear();
        attribute.AddChar(c);
    }
    void AppendToAttributeName(UChar c) { attribute.AddChar(c); }
    void AppendToAttributeValue(UChar c) {
        if (!seen_style && attribute.is("style")) {
            if (c > 126 || style_len + 1 >= sizeof(style)) {
                bad_style = true;
                return;
            }
            style[style_len++] = char(c);
            style[style_len] = 0;
            return;
        }
        if (skip_href || !attribute.is("href"))
            return;
        if (c < 33 || c > 126 || href_len + 1 >= sizeof(href)) {
            bad_href = true;
            return;
        }
        href[href_len++] = char(c);
        href[href_len] = 0;
    }
    // Metadata and comments are tokenized but discarded by the text view.
    void BeginComment() { type = kComment; }
    void BeginDOCTYPE(UChar = 0) { type = kDoctype; }
    void AppendToComment(UChar) {}
    void SetHasEntity() {}
    void SetSelfClosing() {}
    void SetForceQuirks() {}
    void SetPublicIdentifierToEmptyString() {}
    void SetSystemIdentifierToEmptyString() {}
    void AppendToPublicIdentifier(UChar) {}
    void AppendToSystemIdentifier(UChar) {}
    void BeginProcessingInstruction() { type = kComment; }
    void AppendToProcessingInstructionTarget(UChar c) { name.AddChar(c); }
    void AppendToProcessingInstructionData(UChar) {}
    const DataVector &GetProcessingInstructionTarget() const { return name; }
};
} // namespace blink

#include "input_stream_preprocessor.h"
#include "markup_tokenizer_inlines.h"
#include "html_tokenizer.h"
#include "html_tokenizer.inc"
#endif
